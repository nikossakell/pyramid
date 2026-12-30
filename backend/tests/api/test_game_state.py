"""GET /game/state (Fridge Fight): levels_open από τις ημέρες καταγραφής (και η σημερινή), κάρτες μόνο από ανοιγμένα
πακέτα του ίδιου παιδιού, και τι μετρά η σημερινή ημέρα για το αυριανό πακέτο. Τίποτα δεν αποθηκεύεται."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.core.clock import local_today, utcnow
from app.db.models import AuditLog, CardDrop, Meal, MealItem
from app.services.card_service import ensure_yesterday_pack, levels_open, next_pack_at

from .conftest import add_participant, assert_no_numbers, login

# Παγωμένο ρολόι στη στιγμή που ξεκινά το τεστ, όχι σταθερή ημερομηνία: η λήξη του JWT ελέγχεται με το πραγματικό ρολόι.
NOW = utcnow().replace(microsecond=0)
TODAY = local_today(ZoneInfo("Europe/Athens"), NOW)
STATE = "/api/v1/game/state"
ALLOWED = frozenset({"levels_open", "meals", "groups"})


@pytest.fixture
def fixed(app):
    app.state.clock = lambda: NOW
    return app


def add_meal(db, participant_id, day, deleted=False):
    meal = Meal(participant_id=participant_id, eaten_on=day, meal_slot="lunch", source="manual",
                deleted_at=utcnow() if deleted else None)
    meal.items = [MealItem(position=0, food_id="apple", portion="medium", grams=100, ai_suggested=False)]
    db.add(meal)
    db.commit()
    return meal


def add_pack(db, participant_id, day, cards, opened):
    row = CardDrop(participant_id=participant_id, day=day, rule_id="PACK-01", rule_version="0.4", cards=cards, reason="test",
                   opened_at=utcnow() if opened else None)
    db.add(row)
    db.commit()
    return row


def state(client, headers):
    r = client.get(STATE, headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    at = datetime.fromisoformat(body.pop("next_pack_at"))
    assert NOW < at <= NOW + timedelta(hours=25) and at.astimezone(ZoneInfo("Europe/Athens")).hour in (3, 4)     # 4: αλλαγή ώρας
    assert set(body) == {"levels_open", "cards", "today"} and body["today"]["day"] == TODAY.isoformat()
    assert_no_numbers(body, allow_int_keys=ALLOWED)
    return body


def test_zero_logs_opens_level_one(fixed, client):
    _, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    assert state(client, login(client, key)) == {"levels_open": 1, "cards": [],
                                                 "today": {"day": TODAY.isoformat(), "meals": 0, "groups": 0}}


def test_first_log_today_opens_three(fixed, client, db):
    p, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    headers = login(client, key)
    add_meal(db, p.id, TODAY)
    assert state(client, headers)["levels_open"] == 3
    add_meal(db, p.id, TODAY)                                         # δεύτερο γεύμα ίδιας ημέρας: ίδια ημέρα
    add_meal(db, p.id, TODAY - timedelta(days=2))
    assert state(client, headers)["levels_open"] == 4


def test_deleted_meal_lowers_levels_open(fixed, client, db):
    p, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    headers = login(client, key)
    add_meal(db, p.id, TODAY - timedelta(days=1))
    meal = add_meal(db, p.id, TODAY)
    assert state(client, headers)["levels_open"] == 4
    meal.deleted_at = utcnow()                                        # το μοναδικό σημερινό γεύμα διαγράφηκε
    db.commit()
    assert state(client, headers)["levels_open"] == 3
    add_meal(db, p.id, TODAY - timedelta(days=2), deleted=True)
    assert state(client, headers)["levels_open"] == 3


def test_future_meals_do_not_count(fixed, client, db):
    p, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    add_meal(db, p.id, TODAY + timedelta(days=1))
    assert state(client, login(client, key))["levels_open"] == 1


def test_only_opened_packs_count(fixed, client, db):
    p, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=9))
    headers = login(client, key)
    add_pack(db, p.id, TODAY - timedelta(days=3), ["chickpeas"], opened=True)
    add_pack(db, p.id, TODAY - timedelta(days=2), [], opened=True)                    # άδειο
    waiting = add_pack(db, p.id, TODAY - timedelta(days=1), ["tomato"], opened=False)   # περιμένει
    assert state(client, headers)["cards"] == ["chickpeas"]
    for _ in range(2):                                                                # δεύτερο άνοιγμα: δεν μετρά διπλά
        assert client.post(f"/api/v1/cards/{waiting.id}/open", headers=headers).status_code == 200
        assert state(client, headers)["cards"] == ["chickpeas", "tomato"]


def test_drops_of_the_old_rules_are_ignored(fixed, client, db):
    p, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=9))
    old = CardDrop(participant_id=p.id, day=TODAY - timedelta(days=1), rule_id="C-LOG-01", rule_version="0.1", tier="common",
                   reason="old", opened_at=utcnow())
    db.add(old)
    db.commit()
    headers = login(client, key)
    assert state(client, headers)["cards"] == [] and str(old.id) not in [c["id"] for c in client.get("/api/v1/cards", headers=headers).json()]


def test_today_counts_meals_and_encouraged_groups_with_caps(fixed, client, db):
    p, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    headers = login(client, key)
    add_meal(db, p.id, TODAY - timedelta(days=1))                     # χθεσινό: δεν μετρά στο σημερινό
    add_meal(db, p.id, TODAY)
    assert state(client, headers)["today"] == {"day": TODAY.isoformat(), "meals": 1, "groups": 1}
    for _ in range(6):
        add_meal(db, p.id, TODAY)
    assert state(client, headers)["today"] == {"day": TODAY.isoformat(), "meals": 4, "groups": 1}


def test_other_child_never_counts(fixed, client, db):
    a, a_key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    b, b_key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    for i in range(5):
        add_meal(db, b.id, TODAY - timedelta(days=i))
    add_pack(db, b.id, TODAY - timedelta(days=1), ["tomato"], opened=True)
    mine, theirs = state(client, login(client, a_key)), state(client, login(client, b_key))
    assert (mine["levels_open"], mine["cards"], mine["today"]["meals"]) == (1, [], 0)
    assert theirs["levels_open"] == 7 and theirs["cards"] == ["tomato"]


def test_cap_at_84(fixed, client, db):
    p, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=83))
    for i in range(84):
        add_meal(db, p.id, TODAY - timedelta(days=i))
    assert state(client, login(client, key))["levels_open"] == 84


@pytest.mark.parametrize("days,expected", [(0, 1), (-1, 1), (1, 3), (2, 4), (81, 83), (82, 84), (83, 84), (200, 84)])
def test_levels_open_boundaries(days, expected):
    assert levels_open(days) == expected


def test_requires_token_and_writes_nothing(fixed, client, db):
    assert client.get(STATE).status_code == 401
    _, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    headers = login(client, key)
    before = db.query(AuditLog).count()
    state(client, headers)
    state(client, headers)
    assert db.query(AuditLog).count() == before                      # κανένα audit, κανένας πίνακας


# ---------- πότε έρχεται το επόμενο πακέτο ----------

@pytest.mark.parametrize("now,expected", [
    ("2026-12-25T00:30:00+02:00", "2026-12-25T03:00:00+02:00"),      # πριν από τις 03:00: σήμερα
    ("2026-12-25T02:59:59+02:00", "2026-12-25T03:00:00+02:00"),
    ("2026-12-25T03:00:00+02:00", "2026-12-26T03:00:00+02:00"),      # ακριβώς τότε: το σημερινό είναι ήδη έτοιμο
    ("2026-12-25T21:53:00+02:00", "2026-12-26T03:00:00+02:00"),
])
def test_next_pack_at(app, now, expected):
    assert next_pack_at(app.state.settings, datetime.fromisoformat(now).astimezone(timezone.utc)) == datetime.fromisoformat(expected)


def _packs(db, p):
    return db.query(CardDrop).filter_by(participant_id=p.id).all()


def test_yesterdays_pack_is_made_when_the_night_job_did_not_run(app, db):
    """Μόνο μετά την CARD_PACK_HOUR, μόνο το χθεσινό, μία φορά· αλλιώς το timer θα μηδένιζε χωρίς πακέτο."""
    p, _ = add_participant(app, enrollment_date=TODAY - timedelta(days=5))
    add_meal(db, p.id, TODAY - timedelta(days=1))
    catalog, settings = app.state.catalog_store.current(), app.state.settings
    at = lambda h: datetime(TODAY.year, TODAY.month, TODAY.day, h, 30, tzinfo=ZoneInfo("Europe/Athens")).astimezone(timezone.utc)  # noqa: E731
    ensure_yesterday_pack(db, catalog, p, settings, at(2))
    assert _packs(db, p) == []
    for _ in range(2):
        ensure_yesterday_pack(db, catalog, p, settings, at(4))
    assert [(x.day, x.cards) for x in _packs(db, p)] == [(TODAY - timedelta(days=1), ["chickpeas"])]     # πρώτη ημέρα: σίγουρη κάρτα


def test_no_pack_for_the_day_before_enrollment(app, db):
    p, _ = add_participant(app, enrollment_date=TODAY)
    late = datetime(TODAY.year, TODAY.month, TODAY.day, 12, tzinfo=ZoneInfo("Europe/Athens")).astimezone(timezone.utc)
    ensure_yesterday_pack(db, app.state.catalog_store.current(), p, app.state.settings, late)
    assert _packs(db, p) == []


def test_get_cards_makes_the_missing_pack_once(fixed, client, db, monkeypatch):
    monkeypatch.setattr(fixed.state.settings, "CARD_PACK_HOUR", 0)
    p, key = add_participant(fixed, enrollment_date=TODAY - timedelta(days=3))
    add_meal(db, p.id, TODAY - timedelta(days=1))
    headers = login(client, key)
    first, second = (client.get("/api/v1/cards", headers=headers).json() for _ in range(2))
    assert first == second and [(c["day"], c["opened"]) for c in first] == [((TODAY - timedelta(days=1)).isoformat(), False)]
