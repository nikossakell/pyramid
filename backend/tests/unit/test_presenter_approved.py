"""PRESENTER_MODE=approved: κείμενο Krikri μόνο με έγκριση ανθρώπου, για αυτό ακριβώς το σταθερό κείμενο."""
import importlib.util
import json
from pathlib import Path

import pytest

from ai_pipeline.presentation import approved
from ai_pipeline.presentation.approved import APPROVED_PATH, approval_hash, load_approved
from ai_pipeline.presentation.krikri_presenter import KrikriPresenter
from ai_pipeline.presentation.templates import render_fallback
from ai_pipeline.text.krikri_client import ScriptedClient
from rule_engine.models import IntakeStatus as S, NutrientEvaluation
from rule_engine.rules import all_nutrient_rules
from rule_engine.safety_rules import RiskLevel, SafetySignals, evaluate_safety

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("build_presenter_approved", ROOT / "scripts/build_presenter_approved.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
IRON = next(r for r in all_nutrient_rules() if r.nutrient_id == "iron")
TEXT = "Δοκίμασε να τρως πιο συχνά όσπρια, που έχουν σίδηρο."


def decision(status=S.LIKELY_INADEQUATE):
    return IRON.decide(NutrientEvaluation("iron", status, 4, 5.3, "mg/d", {"AR": 7.0, "PRI": 11.0}))


def presenter(text=TEXT, d=None, age=12):
    d = d or decision()
    return KrikriPresenter(ScriptedClient(["δεν καλείται"]), mode="approved",
                           approved={approval_hash(d, render_fallback(d)[1], age): text})


def test_approved_text_is_shown_without_a_model():
    p = presenter()
    for m in (p.prepare(decision(), age_years=11), p.present(decision(), age_years=11)):
        assert (m.source, m.text, m.reason, m.message_key) == ("approved", TEXT, None, None)
    assert p.client is None and p.prepare(decision(), age_years=11).audit()["safety_validator_passed"]


def test_anything_else_gives_the_fixed_text(monkeypatch):
    p, fixed = presenter(), render_fallback(decision())[1]
    for m in (p.prepare(decision(), age_years=15), p.prepare(decision(status=S.UNCERTAIN), age_years=12)):
        assert m.source == "template" and m.reason == "not_approved"
    monkeypatch.setattr(approved, "VALIDATOR_VERSION", "9.9")                    # νέα έκδοση = νέο hash
    m = p.prepare(decision(), age_years=12)
    assert (m.source, m.text) == ("template", fixed)


def test_approved_text_is_still_checked_and_safety_wins():
    m = presenter("Φάε 3 μήλα για σίδηρο.").prepare(decision(), age_years=12)
    assert m.source == "template" and m.reason == "not_approved"
    m = presenter().prepare(decision(), evaluate_safety(SafetySignals(RiskLevel.HIGH, "x")), 12)
    assert m.text is None and m.reason == "safety"


def test_unsigned_entries_and_missing_file_approve_nothing(tmp_path):
    f = tmp_path / "a.json"
    entry = {"hash": "h", "text": "κ", "approved_by": "", "approved_date": ""}
    f.write_text(json.dumps({"entries": [entry]}), encoding="utf-8")
    assert load_approved(f) == {} and load_approved(tmp_path / "none.json") == {}
    f.write_text(json.dumps({"entries": [{**entry, "approved_by": "Δ", "approved_date": "2027-01-10"}]}), encoding="utf-8")
    assert load_approved(f) == {"h": "κ"}


def test_unknown_mode():
    with pytest.raises(ValueError):
        KrikriPresenter(None, mode="other")


@pytest.mark.skipif(not builder.REVIEW.is_file(), reason="η κρίση του γιατρού δεν υπάρχει εδώ")
def test_the_list_is_built_from_the_review_and_signed_only_by_a_person(tmp_path):
    out = tmp_path / "approved.json"
    builder.main(["--out", str(out)])
    doc = json.loads(out.read_text(encoding="utf-8"))
    committed = json.loads(APPROVED_PATH.read_text(encoding="utf-8"))
    strip = lambda d: [{k: v for k, v in e.items() if not k.startswith(("approved", "status"))} for e in d["entries"]]   # noqa: E731
    assert strip(doc) == strip(committed)
    assert all(e["verdict"] == "αποδεκτό ως έχει" and e["approved_by"] == "" for e in doc["entries"])
    assert not {"11", "18", "27", "39"} & {e["review_id"] for e in doc["entries"]}
    builder.main(["--out", str(out), "--approved-by", "Δοκιμή", "--date", "2027-01-10"])
    assert len(load_approved(out)) == len(doc["entries"])
    builder.main(["--out", str(out)])                                                # ανανέωση: η έγκριση μένει
    assert len(load_approved(out)) == len(doc["entries"])
    with pytest.raises(SystemExit):
        builder.main(["--out", str(out), "--approved-by", "Δοκιμή"])
