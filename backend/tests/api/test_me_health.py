"""/health, /clock και /me: το /me δίνει ΜΟΝΟ {arm, avatar_id, photo_available, photo_status, favourite_food} (R1, R2)."""
from datetime import timedelta

import pytest

from app.core.clock import utcnow
from app.db.models import AuditLog, Participant

ME = "/api/v1/me"


def test_health_without_token(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "foods": 24}


def test_clock_without_token(client, app):
    r = client.get("/api/v1/clock")
    body = r.json()
    assert r.status_code == 200 and set(body) == {"timezone", "now", "today"}
    assert body["timezone"] == "Europe/Athens"
    now = app.state.clock()
    assert body["today"] == now.astimezone(app.state.settings.tz).date().isoformat()


def test_me_has_exactly_five_fields(client, child):
    _, _, headers = child
    body = client.get(ME, headers=headers).json()
    assert body == {"arm": "intervention", "avatar_id": None, "photo_available": False,
                    "photo_status": "unavailable", "favourite_food": None}               # DEMO_MODE=false: χωρίς μοντέλα


def test_favourite_food_is_set_once_and_described_without_numbers(client, child, db):
    """Απόφαση 2026-12-17: food_id του καταλόγου (όχι ελεύθερο κείμενο), στο προφίλ (ίδιο σε κάθε συσκευή), μία φορά."""
    p, _, headers = child
    r = client.patch(ME, json={"favourite_food_id": "lentils"}, headers=headers)
    assert r.status_code == 200
    fav = r.json()["favourite_food"]
    assert {k: fav[k] for k in ("food_id", "name_el", "food_group")} == {"food_id": "lentils", "name_el": "Φακές",
                                                                        "food_group": "legumes"}
    assert fav["about_el"].startswith("Φακές:") and not any(ch.isdigit() for ch in fav["about_el"])
    assert "υγιειν" not in fav["about_el"] and "αλάτι" not in fav["about_el"]
    assert client.get(ME, headers=headers).json()["favourite_food"] == fav
    assert client.patch(ME, json={"favourite_food_id": "lentils"}, headers=headers).status_code == 200   # ίδια τιμή
    r = client.patch(ME, json={"favourite_food_id": "apple"}, headers=headers)
    assert r.status_code == 409 and r.json() == {"detail": "favourite_already_set"}
    assert db.query(AuditLog).filter_by(event="favourite_food_set").one().payload == {"food_id": "lentils"}
    assert client.patch(ME, json={"avatar_id": "avatar_03"}, headers=headers).json()["favourite_food"]["food_id"] == "lentils"


@pytest.mark.parametrize("body", [{"favourite_food_id": "Μαρία"}, {"favourite_food_id": None},
                                  {"favourite_food_id": "x" * 65}, {}])
def test_favourite_food_must_be_a_catalog_food(client, child, body):
    _, _, headers = child
    assert client.patch(ME, json=body, headers=headers).status_code == 422


def test_food_about_endpoint(client, child):
    _, _, headers = child
    r = client.get("/api/v1/foods/lentils/about", headers=headers)
    assert r.status_code == 200 and r.json()["food_id"] == "lentils" and r.json()["about_el"]
    assert client.get("/api/v1/foods/nope/about", headers=headers).status_code == 404
    assert client.get("/api/v1/foods/lentils/about").status_code == 401


@pytest.mark.parametrize("settings_overrides", [{"fake_photo": True}])
def test_photo_available_in_demo_unless_suspended(client, child, db):
    p, _, headers = child
    status = lambda: (lambda b: (b["photo_available"], b["photo_status"]))(client.get(ME, headers=headers).json())
    assert status() == (True, "available")
    db.get(Participant, p.id).photo_suspended_until = utcnow() + timedelta(hours=1)
    db.commit()
    assert status() == (False, "suspended")
    body = client.get(ME, headers=headers).json()
    assert set(body) == {"arm", "avatar_id", "photo_available", "photo_status", "favourite_food"}   # καμία ημερομηνία λήξης
    assert "until" not in str(body) and "202" not in str(body)
    db.get(Participant, p.id).photo_suspended_until = utcnow() - timedelta(minutes=1)
    db.commit()
    assert status() == (True, "available")


def test_unavailable_wins_over_suspended_without_models(client, child, db):
    """Χωρίς ρυθμισμένα μοντέλα (DEMO_MODE=false) η κατάσταση είναι unavailable ακόμα κι αν υπάρχει αναστολή: ίδια
    σειρά ελέγχου με το /meals/photo (503 πριν από 403)."""
    p, _, headers = child
    db.get(Participant, p.id).photo_suspended_until = utcnow() + timedelta(hours=1)
    db.commit()
    body = client.get(ME, headers=headers).json()
    assert (body["photo_available"], body["photo_status"]) == (False, "unavailable")
    assert client.patch(ME, json={"avatar_id": "avatar_03"}, headers=headers).json()["photo_status"] == "unavailable"


def test_patch_avatar(client, child, db):
    p, _, headers = child
    r = client.patch(ME, json={"avatar_id": "avatar_03"}, headers=headers)
    assert r.status_code == 200 and r.json()["avatar_id"] == "avatar_03"
    assert db.query(AuditLog).filter_by(event="avatar_changed").one().payload == {"avatar_id": "avatar_03"}
    assert client.patch(ME, json={"avatar_id": None}, headers=headers).json()["avatar_id"] is None


@pytest.mark.parametrize("body", [
    {"avatar_id": "Μαρία"},                          # ελεύθερο κείμενο (π.χ. όνομα) δεν γίνεται δεκτό (R2)
    {"avatar_id": "avatar_99"},
    {"avatar_id": "avatar_01", "name": "Μαρία"},     # κανένα άλλο πεδίο
    {"avatar_id": "x" * 33},
])
def test_patch_rejects_anything_else(client, child, body):
    _, _, headers = child
    assert client.patch(ME, json=body, headers=headers).status_code == 422


def test_me_requires_token(client):
    assert client.get(ME).status_code == 401
    assert client.patch(ME, json={"avatar_id": "avatar_01"}).status_code == 401
