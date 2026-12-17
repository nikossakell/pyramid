"""/meals/confirm, /meals, DELETE /meals/{id}, /days/{day}/complete: επικύρωση, γραμμάρια από τη μερίδα, R1, R3,
idempotency (client_meal_id), απομόνωση μεταξύ παιδιών (404, όχι 403)."""
import uuid
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest

from app.core.clock import local_today, utcnow
from app.db.models import AuditLog, DayStatus, Meal, MealItem
from app.services import meal_service

from .conftest import add_participant, assert_no_numbers, login

CONFIRM, MEALS = "/api/v1/meals/confirm", "/api/v1/meals"


def today():
    return local_today(ZoneInfo("Europe/Athens"), utcnow())


def meal_body(day=None, items=None, **over):
    body = {"client_meal_id": str(uuid.uuid4()),        # νέο κλειδί σε κάθε κλήση = νέο γεύμα
            "eaten_on": (day or today()).isoformat(), "meal_slot": "lunch", "source": "manual",
            "items": items if items is not None else [
                {"food_id": "lentils", "portion": "medium", "ai_suggested": False},
                {"food_id": "wholegrain_bread", "portion": "small", "ai_suggested": True}]}
    body.update(over)
    return body


def test_confirm_stores_grams_from_portion_and_returns_no_numbers(client, child, db):
    p, _, headers = child
    r = client.post(CONFIRM, json=meal_body(), headers=headers)
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {"meal_id", "eaten_on", "meal_slot", "food_groups", "created"}
    assert body["created"] is True and body["meal_slot"] == "lunch" and body["eaten_on"] == today().isoformat()
    assert body["food_groups"] == ["legumes", "whole_grains"]                 # για το S11, στη σειρά εμφάνισης
    assert uuid.UUID(body["meal_id"]) == db.query(Meal).one().id
    assert_no_numbers(body)                                                   # R1: ούτε γραμμάρια
    items = db.query(MealItem).order_by(MealItem.position).all()
    assert [(i.food_id, i.grams, i.ai_suggested) for i in items] == [("lentils", 250.0, False),
                                                                      ("wholegrain_bread", 30.0, True)]
    a = db.query(AuditLog).filter_by(event="meal_confirmed").one()
    assert a.participant_id == p.id and a.payload["n_items"] == 2 and a.payload["n_ai_suggested"] == 1


@pytest.mark.parametrize("change, detail", [
    ({"items": [{"food_id": "pizza", "portion": "medium"}]}, "unknown_food_id"),
    ({"items": []}, None),
    ({"items": [{"food_id": "apple", "portion": "small"}] * 11}, None),
    ({"items": [{"food_id": "apple", "portion": "huge"}]}, None),
    ({"items": [{"food_id": "apple", "portion": "small", "grams": 500}]}, None),     # γραμμάρια από τον client: όχι
    ({"meal_slot": "brunch"}, None),
    ({"source": "ai"}, None),
    ({"eaten_on": "yesterday"}, None),
    ({"note": "κάτι"}, None),
    ({"client_meal_id": "not-a-uuid"}, None),
    ({"client_meal_id": None}, None),
])
def test_confirm_validation(client, child, db, change, detail):
    _, _, headers = child
    r = client.post(CONFIRM, json=meal_body(**change), headers=headers)
    assert r.status_code == 422
    if detail:
        assert r.json() == {"detail": detail}
    assert db.query(Meal).count() == 0


@pytest.mark.parametrize("offset, ok", [(0, True), (1, True), (2, False), (-1, False)])
def test_backdate_window(client, child, offset, ok):
    _, _, headers = child
    r = client.post(CONFIRM, json=meal_body(day=today() - timedelta(days=offset)), headers=headers)
    assert r.status_code == (201 if ok else 422)
    if not ok:
        assert r.json() == {"detail": "eaten_on_out_of_range"}


def test_list_only_own_meals_without_grams(app, client, child):
    _, _, a_headers = child
    _, b_key = add_participant(app)
    b_headers = login(client, b_key)
    client.post(CONFIRM, json=meal_body(), headers=a_headers)
    client.post(CONFIRM, json=meal_body(day=today() - timedelta(days=1), meal_slot="dinner"), headers=a_headers)
    client.post(CONFIRM, json=meal_body(items=[{"food_id": "apple", "portion": "large"}]), headers=b_headers)

    mine = client.get(MEALS, headers=a_headers).json()                      # προεπιλογή: σήμερα
    assert len(mine) == 1 and mine[0]["meal_slot"] == "lunch"
    week = client.get(MEALS, params={"from": (today() - timedelta(days=6)).isoformat(),
                                     "to": today().isoformat()}, headers=a_headers).json()
    assert len(week) == 2 and {m["meal_slot"] for m in week} == {"lunch", "dinner"}
    assert all(set(m) == {"meal_id", "eaten_on", "meal_slot", "source", "created_at", "items"} for m in week)
    assert all(set(i) == {"item_id", "food_id", "name_el", "portion", "food_group", "ai_suggested"} for m in week for i in m["items"])
    assert [(i["food_id"], i["name_el"], i["portion"], i["food_group"], i["ai_suggested"]) for i in mine[0]["items"]] == [
        ("lentils", "Φακές", "medium", "legumes", False),
        ("wholegrain_bread", "Ψωμί ολικής άλεσης", "small", "whole_grains", True)]
    assert mine[0]["source"] == "manual" and mine[0]["created_at"].endswith(("Z", "+00:00"))
    assert_no_numbers(week)
    theirs = client.get(MEALS, headers=b_headers).json()
    assert [i["food_id"] for m in theirs for i in m["items"]] == ["apple"]  # το Β δεν βλέπει γεύματα του Α


@pytest.mark.parametrize("params", [{"from": "2026-11-10", "to": "2026-11-01"}, {"from": "2026-01-01", "to": "2026-03-01"},
                                    {"from": "not-a-date"}])
def test_list_bad_range(client, child, params):
    _, _, headers = child
    assert client.get(MEALS, params=params, headers=headers).status_code == 422


def test_delete_only_own_and_soft(app, client, child, db):
    _, _, a_headers = child
    _, b_key = add_participant(app)
    b_headers = login(client, b_key)
    meal_id = client.post(CONFIRM, json=meal_body(), headers=a_headers).json()["meal_id"]
    assert client.delete(f"{MEALS}/{meal_id}", headers=b_headers).status_code == 404       # όχι 403
    assert client.delete(f"{MEALS}/00000000-0000-0000-0000-000000000000", headers=a_headers).status_code == 404
    assert client.delete(f"{MEALS}/{meal_id}", headers=a_headers).status_code == 204
    assert client.delete(f"{MEALS}/{meal_id}", headers=a_headers).status_code == 404       # ήδη διαγραμμένο
    assert client.get(MEALS, headers=a_headers).json() == []
    db.expire_all()
    assert db.query(Meal).one().deleted_at is not None                                      # soft delete
    assert db.query(AuditLog).filter_by(event="meal_deleted").count() == 1


def test_complete_day(app, client, child, db):
    p, _, headers = child
    url = f"/api/v1/days/{today().isoformat()}/complete"
    r = client.post(url, headers=headers)
    assert r.status_code == 422 and r.json() == {"detail": "day_has_too_few_meals"}
    client.post(CONFIRM, json=meal_body(), headers=headers)
    r = client.post(url, headers=headers)                                                   # ένα γεύμα δεν φτάνει
    assert r.status_code == 422 and r.json() == {"detail": "day_has_too_few_meals"}
    client.post(CONFIRM, json=meal_body(meal_slot="dinner"), headers=headers)
    for _ in range(2):                                                                      # idempotent
        r = client.post(url, headers=headers)
        assert r.status_code == 200 and r.json() == {"day": today().isoformat(), "completed": True}
    assert db.query(DayStatus).filter_by(participant_id=p.id).one().completed_by == "child"
    a = db.query(AuditLog).filter_by(event="day_completed").one()
    assert a.payload["by"] == "child"
    for bad in (today() + timedelta(days=1), today() - timedelta(days=2)):
        r = client.post(f"/api/v1/days/{bad.isoformat()}/complete", headers=headers)
        assert r.status_code == 422 and r.json() == {"detail": "day_out_of_range"}
    _, b_key = add_participant(app)                                     # το Β δεν «κληρονομεί» την ημέρα του Α
    assert client.post(url, headers=login(client, b_key)).json() == {"detail": "day_has_too_few_meals"}


def test_meal_endpoints_require_token(client):
    for method, url in (("post", CONFIRM), ("get", MEALS), ("delete", f"{MEALS}/00000000-0000-0000-0000-000000000000"),
                        ("get", "/api/v1/days"),
                        ("post", f"/api/v1/days/{today().isoformat()}/complete")):
        assert getattr(client, method)(url).status_code == 401


# ---------- idempotency (ουρά offline του PWA: S04δ, S20α) ----------

def test_same_client_meal_id_and_body_returns_the_existing_meal(client, child, db):
    _, _, headers = child
    body = meal_body()
    first = client.post(CONFIRM, json=body, headers=headers)
    assert first.status_code == 201 and first.json()["created"] is True
    for _ in range(2):
        again = client.post(CONFIRM, json=body, headers=headers)
        assert again.status_code == 200
        assert again.json() == {**first.json(), "created": False}
    assert db.query(Meal).count() == 1 and db.query(MealItem).count() == 2          # κανένα διπλό γεύμα
    assert db.query(AuditLog).filter_by(event="meal_confirmed").count() == 1
    assert db.query(AuditLog).filter_by(event="meal_confirm_repeated").count() == 2
    assert len(client.get(MEALS, headers=headers).json()) == 1


@pytest.mark.parametrize("change", [
    {"meal_slot": "dinner"}, {"source": "text"},
    {"items": [{"food_id": "lentils", "portion": "large", "ai_suggested": False},
               {"food_id": "wholegrain_bread", "portion": "small", "ai_suggested": True}]},
    {"items": [{"food_id": "lentils", "portion": "medium", "ai_suggested": False}]},
    {"items": [{"food_id": "wholegrain_bread", "portion": "small", "ai_suggested": True},
               {"food_id": "lentils", "portion": "medium", "ai_suggested": False}]},
    {"items": [{"food_id": "pizza", "portion": "medium"}]},                         # 409 πριν από κάθε άλλο έλεγχο
])
def test_same_client_meal_id_with_different_body_is_a_conflict(client, child, db, change):
    _, _, headers = child
    body = meal_body()
    assert client.post(CONFIRM, json=body, headers=headers).status_code == 201
    r = client.post(CONFIRM, json={**body, **change}, headers=headers)
    assert r.status_code == 409 and r.json() == {"detail": "client_meal_id_conflict"}
    assert db.query(Meal).count() == 1 and db.query(MealItem).count() == 2


def test_different_eaten_on_with_same_client_meal_id_is_a_conflict(client, child):
    _, _, headers = child
    body = meal_body()
    assert client.post(CONFIRM, json=body, headers=headers).status_code == 201
    other_day = {**body, "eaten_on": (today() - timedelta(days=1)).isoformat()}
    assert client.post(CONFIRM, json=other_day, headers=headers).status_code == 409


def test_client_meal_id_is_unique_per_participant_not_globally(app, client, child, db):
    _, _, a_headers = child
    _, b_key = add_participant(app)
    body = meal_body()
    assert client.post(CONFIRM, json=body, headers=a_headers).status_code == 201
    r = client.post(CONFIRM, json=body, headers=login(client, b_key))          # το Β δεν «βλέπει» το κλειδί του Α
    assert r.status_code == 201 and r.json()["created"] is True
    assert db.query(Meal).count() == 2


def test_replay_after_the_backdate_window_still_returns_the_meal(app, client, child, db):
    """Η ουρά offline μπορεί να ξαναστείλει μετά από ημέρες: το ήδη αποθηκευμένο γεύμα δεν γίνεται 422."""
    from app.services import meal_service
    p, _, headers = child
    body = meal_body()
    meal_id = client.post(CONFIRM, json=body, headers=headers).json()["meal_id"]
    args = dict(eaten_on=today(), meal_slot="lunch", source="manual", settings=app.state.settings,
                items=[{**i, "ai_suggested": i.get("ai_suggested", False)} for i in body["items"]],
                now=utcnow() + timedelta(days=5))
    meal, created = meal_service.confirm_meal(db, app.state.catalog_store.current(), p, client_meal_id=uuid.UUID(body["client_meal_id"]),
                                              **args)
    assert str(meal.id) == meal_id and created is False
    with pytest.raises(meal_service.MealError) as e:                          # ΝΕΟ γεύμα εκτός παραθύρου: όχι
        meal_service.confirm_meal(db, app.state.catalog_store.current(), p, client_meal_id=uuid.uuid4(), **args)
    assert (e.value.status_code, e.value.detail) == (422, "eaten_on_out_of_range")
    assert db.query(Meal).count() == 1


def test_client_meal_id_of_a_deleted_meal_is_a_conflict(client, child, db):
    _, _, headers = child
    body = meal_body()
    meal_id = client.post(CONFIRM, json=body, headers=headers).json()["meal_id"]
    assert client.delete(f"{MEALS}/{meal_id}", headers=headers).status_code == 204
    r = client.post(CONFIRM, json=body, headers=headers)
    assert r.status_code == 409 and r.json() == {"detail": "client_meal_id_conflict"}
    assert db.query(Meal).count() == 1 and client.get(MEALS, headers=headers).json() == []


def test_confirm_food_groups_hide_groups_that_are_not_shown(client, child):
    _, _, headers = child
    items = [{"food_id": f, "portion": "small"} for f in ("crisps", "sausage", "apple", "spinach", "apple")]
    r = client.post(CONFIRM, json=meal_body(items=items), headers=headers)
    assert r.status_code == 201 and r.json()["food_groups"] == ["vegetables", "fruit"]   # χωρίς salty_snacks, processed_meat
    only_hidden = client.post(CONFIRM, json=meal_body(items=items[:2]), headers=headers)
    assert only_hidden.status_code == 201 and only_hidden.json()["food_groups"] == []


# ---------- GET /days και αυτόματη «πλήρης ημέρα» (COMPLETE_DAY_MODE, ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ) ----------

DAYS = "/api/v1/days"


def test_list_days(app, client, child):
    _, _, headers = child
    assert client.get(DAYS, headers=headers).json() == [{"day": today().isoformat(), "completed": False}]
    for slot in ("lunch", "dinner"):                                            # πλήρης ημέρα: ≥ 2 γεύματα
        client.post(CONFIRM, json=meal_body(meal_slot=slot), headers=headers)
    client.post(f"{DAYS}/{today().isoformat()}/complete", headers=headers)
    start = today() - timedelta(days=6)
    week = client.get(DAYS, params={"from": start.isoformat(), "to": today().isoformat()}, headers=headers).json()
    assert [d["day"] for d in week] == [(start + timedelta(days=k)).isoformat() for k in range(7)]   # κάθε ημέρα
    assert [d["completed"] for d in week] == [False] * 6 + [True]
    assert all(set(d) == {"day", "completed"} for d in week)                    # όχι ποιος τη σημείωσε
    assert_no_numbers(week)
    _, b_key = add_participant(app)                                             # το Β δεν βλέπει τις ημέρες του Α
    assert client.get(DAYS, headers=login(client, b_key)).json() == [{"day": today().isoformat(), "completed": False}]
    for params in ({"from": "2026-11-10", "to": "2026-11-01"}, {"from": "2026-01-01", "to": "2026-03-01"},
                   {"from": "x"}):
        assert client.get(DAYS, params=params, headers=headers).status_code == 422
    month = client.get(DAYS, params={"from": (today() - timedelta(days=30)).isoformat(), "to": today().isoformat()},
                       headers=headers)
    assert month.status_code == 200 and len(month.json()) == 31


def test_get_days_completes_past_days_with_two_meals(app, client, child, db):
    """Απόφαση 2026-12-17: χωρίς δήλωση. Ημέρα που πέρασε με ≥ 2 γεύματα είναι πλήρης ακόμα κι αν η νυχτερινή εργασία
    δεν έτρεξε· σημειώνεται στο GET /days (completed_by=auto). Η σημερινή, όσα γεύματα κι αν έχει, όχι πριν τελειώσει."""
    _, _, headers = child
    yesterday = today() - timedelta(days=1)
    for slot in ("breakfast", "lunch"):
        client.post(CONFIRM, json=meal_body(day=yesterday, meal_slot=slot), headers=headers)
        client.post(CONFIRM, json=meal_body(meal_slot=slot), headers=headers)
    days = client.get(DAYS, params={"from": yesterday.isoformat(), "to": today().isoformat()}, headers=headers).json()
    assert days == [{"day": yesterday.isoformat(), "completed": True}, {"day": today().isoformat(), "completed": False}]
    status = db.query(DayStatus).one()
    assert (status.day, status.completed_by) == (yesterday, "auto")
    assert db.query(AuditLog).filter_by(event="day_completed").one().payload == {
        "day": yesterday.isoformat(), "n_meals": 2, "by": "auto"}
    client.get(DAYS, params={"from": yesterday.isoformat(), "to": today().isoformat()}, headers=headers)
    assert db.query(AuditLog).filter_by(event="day_completed").count() == 1                      # idempotent


def test_get_days_leaves_a_past_day_with_one_meal_open(app, client, child, db):
    _, _, headers = child
    yesterday = today() - timedelta(days=1)
    client.post(CONFIRM, json=meal_body(day=yesterday, meal_slot="lunch"), headers=headers)
    days = client.get(DAYS, params={"from": yesterday.isoformat(), "to": yesterday.isoformat()}, headers=headers)
    assert days.json() == [{"day": yesterday.isoformat(), "completed": False}] and db.query(DayStatus).count() == 0


def _job(app, db, day):
    from app.services.card_service import run_card_drops
    return run_card_drops(db, app.state.catalog_store.current(), day, app.state.settings, utcnow())


def test_complete_day_defaults():
    from .conftest import make_settings
    s = make_settings()
    assert s.COMPLETE_DAY_MODE == "auto" and s.AUTO_COMPLETE_MIN_MEALS == 2       # Απόφαση 2026-12-17
    with pytest.raises(ValueError):
        make_settings(COMPLETE_DAY_MODE="always")


@pytest.mark.parametrize("settings_overrides", [{"COMPLETE_DAY_MODE": "declared"}])
def test_declared_mode_never_completes_a_day_automatically(app, client, child, db):
    p, _, headers = child
    for slot in ("breakfast", "lunch", "dinner"):
        client.post(CONFIRM, json=meal_body(meal_slot=slot), headers=headers)
    assert "auto_completed" not in _job(app, db, today())
    assert db.query(DayStatus).count() == 0
    assert client.get(DAYS, headers=headers).json()[0]["completed"] is False


@pytest.mark.parametrize("settings_overrides", [{"COMPLETE_DAY_MODE": "auto"}])
def test_auto_mode_completes_days_with_enough_meals(app, client, child, db):
    p, _, headers = child
    yesterday = today() - timedelta(days=1)
    client.post(CONFIRM, json=meal_body(day=yesterday, meal_slot="breakfast"), headers=headers)   # χθες: 1 γεύμα
    for slot in ("breakfast", "lunch"):                                                          # σήμερα: 2 γεύματα
        client.post(CONFIRM, json=meal_body(meal_slot=slot), headers=headers)

    assert _job(app, db, yesterday)["auto_completed"] == 0                       # 1 < AUTO_COMPLETE_MIN_MEALS
    assert db.query(DayStatus).count() == 0
    first = _job(app, db, today())
    assert first["auto_completed"] == 1
    status = db.query(DayStatus).one()
    assert (status.day, status.completed, status.completed_by) == (today(), True, "auto")
    assert status.completed_at is not None
    assert db.query(AuditLog).filter_by(event="day_completed").one().payload["by"] == "auto"
    from app.db.models import CardDrop
    assert "C-DAY-01" in {c.rule_id for c in db.query(CardDrop).filter_by(day=today())}   # η σήμανση ΠΡΙΝ από τις κάρτες
    assert _job(app, db, today())["auto_completed"] == 0                         # idempotent
    assert db.query(AuditLog).filter_by(event="day_completed").count() == 1
    assert client.get(DAYS, headers=headers).json() == [{"day": today().isoformat(), "completed": True}]

    # Η δήλωση του παιδιού μένει διαθέσιμη και υπερισχύει.
    r = client.post(f"{DAYS}/{today().isoformat()}/complete", headers=headers)
    assert r.status_code == 200 and r.json()["completed"] is True
    db.expire_all()
    assert db.query(DayStatus).filter_by(day=today()).one().completed_by == "child"
    assert db.query(AuditLog).filter_by(event="day_completed").order_by(AuditLog.id.desc()).first().payload == {
        "day": today().isoformat(), "n_meals": 2, "by": "child", "was": "auto"}
    r = client.post(f"{DAYS}/{yesterday.isoformat()}/complete", headers=headers)                 # 1 γεύμα: όχι
    assert r.status_code == 422 and r.json() == {"detail": "day_has_too_few_meals"}
    client.post(CONFIRM, json=meal_body(day=yesterday, meal_slot="dinner"), headers=headers)
    r = client.post(f"{DAYS}/{yesterday.isoformat()}/complete", headers=headers)                 # 2 γεύματα: ναι
    assert r.status_code == 200
    assert _job(app, db, yesterday)["auto_completed"] == 0                       # ποτέ child -> auto
    db.expire_all()
    assert {s.completed_by for s in db.query(DayStatus)} == {"child"}


@pytest.mark.parametrize("settings_overrides", [{"COMPLETE_DAY_MODE": "auto", "AUTO_COMPLETE_MIN_MEALS": 3}])
def test_auto_mode_threshold_is_a_setting_and_ignores_deleted_meals(app, client, child, db):
    _, _, headers = child
    ids = [client.post(CONFIRM, json=meal_body(meal_slot=s), headers=headers).json()["meal_id"]
           for s in ("breakfast", "lunch", "dinner")]
    client.delete(f"{MEALS}/{ids[0]}", headers=headers)
    assert _job(app, db, today())["auto_completed"] == 0                         # 2 ενεργά < 3
    client.post(CONFIRM, json=meal_body(meal_slot="snack"), headers=headers)
    assert _job(app, db, today())["auto_completed"] == 1


# ---------- Μερίδα: μόνο στο /meals/confirm, ποτέ αλλαγή μετά (Απόφαση 2026-12-10) ----------

def test_saved_portion_cannot_be_edited(app, client, child, db):
    """Κανένα PATCH/PUT κάτω από το /meals: η μερίδα γράφεται μία φορά στο confirm και δεν αλλάζει ποτέ."""
    _, _, headers = child
    meal_id = client.post(CONFIRM, json=meal_body(), headers=headers).json()["meal_id"]
    paths = {p: ops for p, ops in client.get("/openapi.json").json()["paths"].items() if "/meals" in p}
    assert paths and not any({"patch", "put"} & set(ops) for ops in paths.values())
    for method in ("patch", "put"):
        r = getattr(client, method)(f"{MEALS}/{meal_id}", json={"items": [{"food_id": "apple", "portion": "large"}]},
                                    headers=headers)
        assert r.status_code == 405
    db.expire_all()
    assert {i.portion for i in db.query(Meal).one().items} == {i["portion"] for i in meal_body()["items"]}



# ---------- Διαγραφή τροφίμου ή γεύματος: ΜΟΝΟ σήμερα (Απόφαση 2026-12-10) ----------

def _item_ids(client, headers, meal_id):
    meal = next(m for m in client.get(MEALS, headers=headers).json() if m["meal_id"] == meal_id)
    return [i["item_id"] for i in meal["items"]]


def test_delete_item_today_soft_with_audit(client, child, db):
    p, _, headers = child
    meal_id = client.post(CONFIRM, json=meal_body(), headers=headers).json()["meal_id"]
    first, second = _item_ids(client, headers, meal_id)
    r = client.delete(f"{MEALS}/{meal_id}/items/{first}", headers=headers)
    assert r.status_code == 200 and r.json() == {"meal_deleted": False}
    assert [i["food_id"] for m in client.get(MEALS, headers=headers).json() for i in m["items"]] == ["wholegrain_bread"]
    assert client.delete(f"{MEALS}/{meal_id}/items/{first}", headers=headers).status_code == 404       # ήδη διαγραμμένο
    db.expire_all()
    meal = db.query(Meal).one()
    assert meal.deleted_at is None and len(meal.all_items) == 2 and [i.food_id for i in meal.items] == ["wholegrain_bread"]
    row = db.query(AuditLog).filter_by(event="meal_item_deleted").one()
    assert row.participant_id == p.id
    assert row.payload["meal_id"] == meal_id and row.payload["food_id"] == "lentils"
    assert row.payload["eaten_on"] == today().isoformat() and "at" in row.payload
    assert set(row.payload) == {"meal_id", "food_id", "eaten_on", "at"}                                # κανένα ελεύθερο κείμενο


def test_deleting_the_last_item_deletes_the_meal(client, child, db):
    _, _, headers = child
    meal_id = client.post(CONFIRM, json=meal_body(), headers=headers).json()["meal_id"]
    first, second = _item_ids(client, headers, meal_id)
    assert client.delete(f"{MEALS}/{meal_id}/items/{first}", headers=headers).json() == {"meal_deleted": False}
    assert client.delete(f"{MEALS}/{meal_id}/items/{second}", headers=headers).json() == {"meal_deleted": True}
    assert client.get(MEALS, headers=headers).json() == []
    assert client.delete(f"{MEALS}/{meal_id}", headers=headers).status_code == 404
    db.expire_all()
    assert db.query(Meal).one().deleted_at is not None and db.query(MealItem).count() == 2              # γραμμές μένουν
    assert db.query(AuditLog).filter_by(event="meal_deleted").one().payload["reason"] == "last_item"


def test_backdated_meal_is_locked(client, child, db):
    """Καταγράφηκε σήμερα για χθες: eaten_on ≠ σήμερα, άρα δεν διαγράφεται (ούτε τρόφιμο ούτε γεύμα)."""
    _, _, headers = child
    meal_id = client.post(CONFIRM, json=meal_body(day=today() - timedelta(days=1)), headers=headers).json()["meal_id"]
    meal = next(m for m in client.get(MEALS, params={"from": (today() - timedelta(days=1)).isoformat()},
                                      headers=headers).json() if m["meal_id"] == meal_id)
    item = meal["items"][0]["item_id"]
    for url in (f"{MEALS}/{meal_id}", f"{MEALS}/{meal_id}/items/{item}"):
        r = client.delete(url, headers=headers)
        assert r.status_code == 409 and r.json() == {"detail": "meal_locked"}
    db.expire_all()
    assert db.query(Meal).one().deleted_at is None and all(i.deleted_at is None for i in db.query(MealItem))
    assert db.query(AuditLog).filter(AuditLog.event.in_(["meal_deleted", "meal_item_deleted"])).count() == 0


def test_yesterdays_meal_is_locked_the_next_day(app, client, child, db):
    p, _, headers = child
    meal_id = uuid.UUID(client.post(CONFIRM, json=meal_body(), headers=headers).json()["meal_id"])
    item_id = db.query(MealItem).first().id
    settings, tomorrow = app.state.settings, utcnow() + timedelta(days=1)
    for call in (lambda: meal_service.delete_meal(db, p, meal_id, settings, tomorrow),
                 lambda: meal_service.delete_meal_item(db, p, meal_id, item_id, settings, tomorrow)):
        with pytest.raises(meal_service.MealError) as e:
            call()
        assert (e.value.status_code, e.value.detail) == (409, "meal_locked")


def test_other_childs_meal_and_item_are_404(app, client, child):
    _, _, a_headers = child
    _, b_key = add_participant(app)
    b_headers = login(client, b_key)
    meal_id = client.post(CONFIRM, json=meal_body(), headers=a_headers).json()["meal_id"]
    item = _item_ids(client, a_headers, meal_id)[0]
    assert client.delete(f"{MEALS}/{meal_id}/items/{item}", headers=b_headers).status_code == 404
    assert client.delete(f"{MEALS}/{meal_id}/items/{uuid.uuid4()}", headers=a_headers).status_code == 404
    other = client.post(CONFIRM, json=meal_body(meal_slot="dinner"), headers=a_headers).json()["meal_id"]
    assert client.delete(f"{MEALS}/{other}/items/{item}", headers=a_headers).status_code == 404     # τρόφιμο άλλου γεύματος


@pytest.mark.parametrize("utc_hour, local, allowed", [
    (21, "23:59 την ίδια ημέρα", True),          # 21:59 UTC = 23:59 Αθήνα (χειμώνας, UTC+2)
    (22, "00:01 την επόμενη", False),            # 22:01 UTC = 00:01 Αθήνα: νέα ημέρα, το γεύμα κλείδωσε
])
def test_midnight_in_athens(app, client, child, db, utc_hour, local, allowed):
    from datetime import date, datetime, timezone
    p, _, _ = child
    eaten = date(2026, 12, 10)
    logged_at = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
    catalog, settings = app.state.catalog_store.current(), app.state.settings
    meal, _ = meal_service.confirm_meal(db, catalog, p, client_meal_id=uuid.uuid4(), eaten_on=eaten, meal_slot="dinner",
                                        source="manual", items=[{"food_id": "apple", "portion": "medium",
                                                                 "ai_suggested": False}], settings=settings, now=logged_at)
    now = datetime(2026, 12, 10, utc_hour, 59 if allowed else 1, tzinfo=timezone.utc)
    if allowed:
        meal_service.delete_meal(db, p, meal.id, settings, now)
        assert meal.deleted_at is not None, local
    else:
        with pytest.raises(meal_service.MealError) as e:
            meal_service.delete_meal(db, p, meal.id, settings, now)
        assert e.value.detail == "meal_locked", local


def test_deleted_item_is_left_out_of_days_feedback_and_cards(app, client, child, db):
    from app.services.card_service import _activities
    p, _, headers = child
    items = [{"food_id": "apple", "portion": "medium"}, {"food_id": "milk", "portion": "medium"}]
    meal_id = client.post(CONFIRM, json=meal_body(items=items), headers=headers).json()["meal_id"]
    second = client.post(CONFIRM, json=meal_body(meal_slot="dinner", items=items[:1]), headers=headers).json()["meal_id"]
    groups = client.get("/api/v1/feedback/today", headers=headers).json()["food_groups_today"]
    assert {"fruit", "dairy"} <= set(groups)
    milk = _item_ids(client, headers, meal_id)[1]
    assert client.delete(f"{MEALS}/{meal_id}/items/{milk}", headers=headers).status_code == 200
    assert "dairy" not in client.get("/api/v1/feedback/today", headers=headers).json()["food_groups_today"]
    db.expire_all()
    acts = _activities(db, app.state.catalog_store.current(), p, today())
    assert acts[today()].confirmed_meals == 2 and "dairy" not in acts[today()].food_groups
    assert client.delete(f"{MEALS}/{second}", headers=headers).status_code == 204
    r = client.post(f"/api/v1/days/{today().isoformat()}/complete", headers=headers)
    assert r.status_code == 422 and r.json() == {"detail": "day_has_too_few_meals"}                  # 1 ενεργό γεύμα
    db.expire_all()
    assert _activities(db, app.state.catalog_store.current(), p, today())[today()].confirmed_meals == 1


# ---- Πλήρης ημέρα και διαγραφή: < 2 τρόφιμα → μη πλήρης (Απόφαση 2026-12-10)

def _complete_today_with(client, headers, *meals_items):
    ids = [client.post(CONFIRM, json=meal_body(meal_slot=slot, items=items), headers=headers).json()["meal_id"]
           for slot, items in zip(("breakfast", "lunch", "dinner"), meals_items)]
    assert client.post(f"/api/v1/days/{today().isoformat()}/complete", headers=headers).status_code == 200
    return ids


def _today_completed(client, headers):
    return client.get(DAYS, headers=headers).json()[-1]["completed"]


APPLE = {"food_id": "apple", "portion": "medium"}
MILK = {"food_id": "milk", "portion": "medium"}


def test_completed_day_reopens_when_foods_drop_below_two(client, child, db):
    _, _, headers = child
    breakfast, lunch = _complete_today_with(client, headers, [APPLE], [MILK])
    assert _today_completed(client, headers)
    item = _item_ids(client, headers, lunch)[0]
    assert client.delete(f"{MEALS}/{lunch}/items/{item}", headers=headers).json() == {"meal_deleted": True}
    assert _today_completed(client, headers) is False                                       # 1 τρόφιμο έμεινε
    db.expire_all()
    status = db.query(DayStatus).one()
    assert (status.completed, status.completed_at, status.completed_by) == (False, None, None)
    event = db.query(AuditLog).filter_by(event="day_reopened").one()
    assert event.payload == {"day": today().isoformat(), "n_foods": 1, "was": "child", "reason": "too_few_foods"}
    # μπορεί να δηλωθεί ξανά πλήρης όταν έχει πάλι δύο γεύματα
    client.post(CONFIRM, json=meal_body(meal_slot="dinner", items=[MILK]), headers=headers)
    assert client.post(f"/api/v1/days/{today().isoformat()}/complete", headers=headers).status_code == 200
    assert _today_completed(client, headers)


def test_completed_day_stays_complete_with_two_foods_left(client, child, db):
    _, _, headers = child
    breakfast, lunch = _complete_today_with(client, headers, [APPLE, MILK], [APPLE])
    item = _item_ids(client, headers, breakfast)[1]
    assert client.delete(f"{MEALS}/{breakfast}/items/{item}", headers=headers).status_code == 200    # 3 → 2
    assert _today_completed(client, headers)
    db.expire_all()
    assert db.query(AuditLog).filter_by(event="day_reopened").count() == 0


def test_deleting_a_whole_meal_also_reopens_the_day(client, child, db):
    _, _, headers = child
    breakfast, lunch = _complete_today_with(client, headers, [APPLE, MILK], [APPLE])
    assert client.delete(f"{MEALS}/{breakfast}", headers=headers).status_code == 204          # 3 → 1
    assert _today_completed(client, headers) is False
    db.expire_all()
    assert db.query(AuditLog).filter_by(event="day_reopened").one().payload["n_foods"] == 1


def test_one_meal_with_two_foods_keeps_the_day_complete(client, child):
    """Το όριο είναι τρόφιμα, όχι γεύματα: έμεινε ένα γεύμα με δύο τρόφιμα → η ημέρα μένει πλήρης."""
    _, _, headers = child
    breakfast, lunch = _complete_today_with(client, headers, [APPLE, MILK], [APPLE])
    assert client.delete(f"{MEALS}/{lunch}", headers=headers).status_code == 204              # 3 → 2, 1 γεύμα
    assert _today_completed(client, headers)


def test_reopening_and_deletion_are_one_transaction(app, client, child, db, monkeypatch):
    """Αν αποτύχει η αλλαγή της ημέρας, δεν γράφεται ούτε η διαγραφή."""
    p, _, headers = child
    breakfast, lunch = _complete_today_with(client, headers, [APPLE], [MILK])

    def boom(*a, **k):
        raise RuntimeError("audit down")
    monkeypatch.setattr(meal_service, "_reopen_if_too_few_foods", boom)
    with pytest.raises(RuntimeError):
        meal_service.delete_meal(db, p, uuid.UUID(lunch), app.state.settings, utcnow())
    db.rollback()
    db.expire_all()
    assert db.get(Meal, uuid.UUID(lunch)).deleted_at is None and db.query(DayStatus).one().completed
