"""Decision 2026-12-04: five classification-only food groups (refined_grains, potatoes, sweets_snacks, sugary_drinks,
fats_oils), shown=false, not in ENCOURAGED_GROUPS, no keywords.

Proved here:
  1. For the same meals, feedback messages, food_groups_today, rule decisions and cards are exactly the same with and
     without the five groups in food_groups.csv / display_food_groups.csv.
  2. The validator's word lists are unchanged and the new groups are not in the presentation lexicon.
  3. A template asked to name a new group fails instead of producing text (no message can ever mention them).
  4. Nutrients of a food in a new group count normally; the group itself never shows up for the child.
"""
import shutil
import uuid
from dataclasses import replace
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from ai_pipeline.presentation.lexicon import load_lexicon
from ai_pipeline.presentation.templates import TemplateError, render_fallback
from app.core.clock import local_today, utcnow
from app.db.models import CardDrop, FeedbackRecord
from app.services.card_service import run_card_drops
from app.services.food_catalog import drv_unit_numerators
from app.services.food_data import load_food_tables
from rule_engine.card_rules import ENCOURAGED_GROUPS

from .conftest import DATA, FIXTURE_FILES, add_participant, build_app, login
from .test_feedback import split_menu

NEW_GROUPS = ("refined_grains", "potatoes", "sweets_snacks", "sugary_drinks", "fats_oils")
NEW_LABELS = ("Ψωμί και δημητριακά (λευκά)", "Πατάτες", "Γλυκά", "Αναψυκτικά", "Λίπη και έλαια",
              "εξευγενισμένα", "αναψυκτικ", "γλυκά", "λίπη")
MENU = [("milk", "medium"), ("wholegrain_bread", "medium"), ("chicken", "medium"), ("apple", "medium"),
        ("crisps", "small"), ("spinach", "medium")]


def _today():
    return local_today(ZoneInfo("Europe/Athens"), utcnow())


def _baseline_data_dir(tmp_path):
    """A copy of data/ without the five new groups (the state before the decision)."""
    out = tmp_path / "data_before"
    out.mkdir()
    for f in DATA.glob("*.csv"):
        shutil.copy(f, out / f.name)
    for name in ("food_groups.csv", "display_food_groups.csv"):
        lines = (out / name).read_text(encoding="utf-8").splitlines()
        (out / name).write_text("\n".join(l for l in lines if l.split(",")[0] not in NEW_GROUPS) + "\n",
                                encoding="utf-8")
    return out


def _run(app, menu, days=3):
    """Log the same meals on `days` complete days, then read feedback and run the card job for yesterday."""
    with TestClient(app) as client:
        participant, key = add_participant(app, enrollment_date=_today() - timedelta(days=10))
        headers = login(client, key)
        for k in range(days):
            day = (_today() - timedelta(days=k)).isoformat()
            items = [{"food_id": f, "portion": p} for f, p in menu]
            for slot, part in split_menu(items):        # πλήρης ημέρα: ≥ 2 γεύματα, ίδια σύνολα
                r = client.post("/api/v1/meals/confirm", headers=headers, json={
                    "client_meal_id": str(uuid.uuid4()), "eaten_on": day, "meal_slot": slot, "source": "manual",
                    "items": part})
                assert r.status_code == 201, r.text
            assert client.post(f"/api/v1/days/{day}/complete", headers=headers).status_code == 200
        body = client.get("/api/v1/feedback/today", headers=headers).json()
        with app.state.sessionmaker() as db:
            record = db.query(FeedbackRecord).one()
            decisions = [(d["rule_id"], d["status"]) for d in record.engine_audit["decisions"]]
            intake = {d["rule_id"]: d.get("research_values", {}).get("usual_intake")
                      for d in record.engine_audit["decisions"]}
            run_card_drops(db, app.state.catalog_store.current(), _today() - timedelta(days=1))
            cards = sorted(c.rule_id for c in db.query(CardDrop).filter_by(participant_id=participant.id))
    return {"messages": [m["text"] for m in body["messages"]], "food_groups_today": body["food_groups_today"],
            "decisions": decisions, "cards": cards}, intake


@pytest.fixture
def menu_overrides():
    return {"MEAL_BACKDATE_DAYS": 6}


def test_same_meals_same_output_with_and_without_the_new_groups(tmp_path, menu_overrides):
    before = build_app(DATA_DIR=_baseline_data_dir(tmp_path), **menu_overrides)
    after = build_app(**menu_overrides)
    assert {g.code for g in after.state.catalog_store.current().display_groups} - \
           {g.code for g in before.state.catalog_store.current().display_groups} == set(NEW_GROUPS)
    out_before, _ = _run(before, MENU)
    out_after, _ = _run(after, MENU)
    assert out_before["messages"] and out_before["cards"]          # the scenario does produce messages and cards
    assert out_after == out_before
    for app in (before, after):
        app.state.engine.dispose()


def test_validator_word_lists_unchanged_and_new_groups_not_in_lexicon(tmp_path):
    before = load_lexicon(_baseline_data_dir(tmp_path))
    after = load_lexicon(DATA)
    assert set(after.food_groups) == set(before.food_groups)
    assert not set(NEW_GROUPS) & set(after.food_groups)
    assert {s for g in after.food_groups.values() for s in g.stems} == \
           {s for g in before.food_groups.values() for s in g.stems}
    assert not set(NEW_GROUPS) & ENCOURAGED_GROUPS


def test_a_template_never_names_a_new_group():
    from rule_engine.models import IntakeStatus, RuleDecision
    lexicon = load_lexicon(DATA)
    probe = RuleDecision(rule_id="R-FE-01", rule_version="0.1", nutrient_id="iron",
                         status=IntakeStatus.LIKELY_INADEQUATE, days_used=3, citation="test",
                         food_group_hint=("legumes",))
    render_fallback(probe, lexicon)                                  # a known group renders
    for group in NEW_GROUPS:
        with pytest.raises(TemplateError, match="unknown food groups"):
            render_fallback(replace(probe, food_group_hint=(group,)), lexicon)


def test_nutrients_of_a_new_group_food_count_but_the_group_is_never_shown(tmp_path, menu_overrides):
    app = build_app(**menu_overrides)
    files = {t: tmp_path / p.name for t, p in FIXTURE_FILES.items()}
    for t, p in FIXTURE_FILES.items():
        shutil.copy(p, files[t])
    with files["foods"].open("a", encoding="utf-8") as f:
        f.write("fixture_white_bread,Λευκό ψωμί δοκιμής,,refined_grains,fixture,wb,false,test fixture\n")
    with files["food_nutrients"].open("a", encoding="utf-8") as f:
        f.write("fixture_white_bread,sodium,0.5\nfixture_white_bread,iron,3.6\nfixture_white_bread,calcium,150\n")
    with files["food_portions"].open("a", encoding="utf-8") as f:
        f.write("".join(f"fixture_white_bread,{s},{g},group_default,fixture,test fixture\n"
                        for s, g in (("small", 30), ("medium", 60), ("large", 90))))
    ref = app.state.catalog_store.ref
    with app.state.sessionmaker() as db:
        load_food_tables(db, files, display_groups=ref.display_codes(), drv_units=drv_unit_numerators(ref.efsa_drv_csv))
        db.commit()
    base = build_app(**menu_overrides)
    out_base, intake_base = _run(base, MENU)
    out_new, intake_new = _run(app, [*MENU, ("fixture_white_bread", "medium")])
    assert intake_new["R-NA-01"] > intake_base["R-NA-01"]          # sodium of the white bread is counted
    assert out_new["food_groups_today"] == out_base["food_groups_today"]   # refined_grains never shown
    assert out_new["cards"] == out_base["cards"]                   # not an encouraged group: no variety change
    text = " ".join(out_new["messages"])
    assert not any(label in text for label in NEW_LABELS)
    for a in (app, base):
        a.state.engine.dispose()
