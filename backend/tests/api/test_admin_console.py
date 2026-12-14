"""Endpoints της κονσόλας (βήμα 4, Απόφαση 2026-12-13): φίλτρα και σελίδες στα alerts, «Ανέλαβα»/«Κλείσιμο», /admin/me,
άρση αναστολής φωτογραφίας (pi), κατάσταση συστήματος με εργασίες και outbox email, ρόλοι."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utcnow
from app.db.models import AlertNotification, AuditLog, JobRun, Participant
from app.services import alert_service
from app.services.suggestion_service import photo_status, record_rejection

from .conftest import LOCAL_CLIENT, add_participant, add_staff, admin_headers, build_app

ALERTS = "/api/v1/admin/alerts"


@pytest.fixture
def console():
    app = build_app()
    with TestClient(app, client=LOCAL_CLIENT) as c:
        yield app, c
    app.state.engine.dispose()


def make_alerts(app, specs):
    ids = []
    with app.state.sessionmaker() as db:
        for i, (category, severity) in enumerate(specs):
            p, _ = add_participant(app)
            a = alert_service.create_alert(db, p.id, "safety", category, severity=severity,
                                           now=utcnow() - timedelta(minutes=len(specs) - i))
            ids.append(str(a.id))
        db.commit()
    return ids                                       # από το παλιότερο στο νεότερο


# ---------- λίστα: φίλτρα, σελίδες ----------

def test_alert_filters_and_pagination(console):
    app, c = console
    ids = make_alerts(app, [("self_harm", "high"), ("purging", "high"), ("weight_control", "medium"),
                            ("self_harm", "medium"), ("purging", "high")])
    h = admin_headers(app, "oncall")
    r = c.get(ALERTS, headers=h)
    assert r.headers["X-Total-Count"] == "5" and [a["id"] for a in r.json()] == ids[::-1]   # νεότερο πρώτο
    r = c.get(ALERTS, headers=h, params={"limit": 2, "offset": 2})
    assert r.headers["X-Total-Count"] == "5" and [a["id"] for a in r.json()] == [ids[2], ids[1]]
    r = c.get(ALERTS, headers=h, params={"severity": "high"})
    assert r.headers["X-Total-Count"] == "3" and {a["severity"] for a in r.json()} == {"high"}
    r = c.get(ALERTS, headers=h, params={"category": "self_harm", "severity": "medium"})
    assert [a["id"] for a in r.json()] == [ids[3]]
    c.post(f"{ALERTS}/{ids[0]}/status", headers=h, json={"status": "in_progress"})
    r = c.get(ALERTS, headers=h, params={"status": "in_progress"})
    assert [a["id"] for a in r.json()] == [ids[0]] and r.headers["X-Total-Count"] == "1"
    assert c.get(ALERTS, headers=h, params={"category": "Self harm!"}).status_code == 422
    assert c.get(ALERTS, headers=h, params={"severity": "low"}).status_code == 422
    for bad in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
        assert c.get(ALERTS, headers=h, params=bad).status_code == 422


def test_list_shows_code_category_severity_only(console):
    app, c = console
    make_alerts(app, [("purging", "high")])
    [a] = c.get(ALERTS, headers=admin_headers(app, "oncall")).json()
    assert set(a) == {"id", "participant_id", "kind", "category", "severity", "source", "blocks_feedback", "status",
                      "note", "created_at", "updated_at", "read",
                      "help_messages_count"}  # note: η μία σημείωση του προσωπικού (σημείο 4)
    assert a["note"] is None


# ---------- κατάσταση: «Ανέλαβα», «Κλείσιμο» ----------

def test_status_is_take_or_close_only_and_records_the_actor(console):
    app, c = console
    [aid] = make_alerts(app, [("purging", "high")])
    staff, _ = add_staff(app, "oncall", "oncall-a")
    h = admin_headers(app, "oncall", staff=staff)
    assert c.post(f"{ALERTS}/{aid}/status", headers=h, json={"status": "new"}).status_code == 422
    r = c.post(f"{ALERTS}/{aid}/status", headers=h, json={"status": "in_progress", "note": "κάλεσα τον παιδίατρο"})
    assert r.status_code == 200 and r.json()["status"] == "in_progress"
    detail = c.get(f"{ALERTS}/{aid}", headers=h).json()
    assert detail["note"] == "κάλεσα τον παιδίατρο"
    changed = [e for e in detail["events"] if e["event"] == "status_changed"][-1]
    assert (changed["actor_role"], changed["to_status"]) == ("oncall", "in_progress")
    assert all("note" not in e and "staff_id" not in e for e in detail["events"])
    assert "staff_id" not in str(detail) and "label" not in str(detail) and "oncall-a" not in str(detail)   # μόνο ρόλος
    with app.state.sessionmaker() as db:
        row = db.query(AuditLog).filter_by(event="alert_status_changed").one()
        assert row.payload["staff_id"] == str(staff.id)                                       # λογοδοσία
    assert c.post(f"{ALERTS}/{aid}/status", headers=h, json={"status": "closed"}).json()["status"] == "closed"


# ---------- /admin/me ----------

@pytest.mark.parametrize("role", ["pi", "oncall"])
def test_me_shows_label_and_role_only(console, role):
    app, c = console
    staff, _ = add_staff(app, role, f"{role}-me")
    r = c.get("/api/v1/admin/me", headers=admin_headers(app, role, staff=staff))
    assert r.status_code == 200 and r.json() == {"label": f"{role}-me", "role": role}


# ---------- αναστολές φωτογραφίας ----------

def _suspend(app, n=5):
    p, _ = add_participant(app)
    now = utcnow()
    with app.state.sessionmaker() as db:
        part = db.get(Participant, p.id)
        for _ in range(n):
            record_rejection(db, part, "content", app.state.settings, now)
    return p.id, now


def test_pi_lifts_a_suspension_and_counting_restarts(console):
    app, c = console
    pid, _ = _suspend(app)
    pi_staff, _ = add_staff(app, "pi", "pi-a")
    pi = admin_headers(app, "pi", staff=pi_staff)
    [row] = c.get("/api/v1/admin/photo-suspensions", headers=pi).json()
    assert row["participant_id"] == str(pid) and row["n_rejections"] == 5
    assert c.post(f"/api/v1/admin/photo-suspensions/{pid}/lift", headers=admin_headers(app, "oncall")).status_code == 403
    r = c.post(f"/api/v1/admin/photo-suspensions/{pid}/lift", headers=pi)
    assert r.status_code == 200 and r.json() == {"participant_id": str(pid), "photo_suspended_until": None}
    assert c.get("/api/v1/admin/photo-suspensions", headers=pi).json() == []
    assert c.post(f"/api/v1/admin/photo-suspensions/{pid}/lift", headers=pi).status_code == 404
    with app.state.sessionmaker() as db:
        part = db.get(Participant, pid)
        assert photo_status(part, app.state.photo_pipeline, utcnow()) != "suspended"
        lifted = db.query(AuditLog).filter_by(event="photo_suspension_lifted").one()
        assert lifted.participant_id == pid and lifted.payload == {"staff_id": str(pi_staff.id)}
        record_rejection(db, part, "content", app.state.settings, utcnow())       # οι 5 παλιές δεν μετράνε
        assert db.query(AuditLog).filter_by(event="photo_suspended").count() == 1
        assert photo_status(db.get(Participant, pid), app.state.photo_pipeline, utcnow()) != "suspended"


def test_lift_unknown_or_not_suspended_is_404(console):
    app, c = console
    p, _ = add_participant(app)
    pi = admin_headers(app, "pi")
    assert c.post(f"/api/v1/admin/photo-suspensions/{p.id}/lift", headers=pi).status_code == 404
    assert c.post("/api/v1/admin/photo-suspensions/00000000-0000-0000-0000-000000000000/lift",
                  headers=pi).status_code == 404


# ---------- κατάσταση συστήματος ----------

def test_system_status_shows_last_run_per_job_and_email_failures(console):
    app, c = console
    now = utcnow()
    make_alerts(app, [("purging", "high"), ("self_harm", "high")])
    with app.state.sessionmaker() as db:
        db.add_all([JobRun(job="daily_card_drops", started_at=now - timedelta(days=1), status="ok", count=3),
                    JobRun(job="daily_card_drops", started_at=now - timedelta(hours=1), status="failed"),
                    JobRun(job="alert_notifications", started_at=now - timedelta(minutes=5), status="ok", count=0)])
        first, second = db.query(AlertNotification).order_by(AlertNotification.id).all()
        first.status, first.attempts, first.last_error = "failed", 5, "SMTPResponseException 451"
        second.attempts = 2
        db.commit()
    body = c.get("/api/v1/admin/system-status", headers=admin_headers(app, "oncall")).json()
    assert [(j["job"], j["status"], j["count"]) for j in body["jobs"]] == [
        ("alert_notifications", "ok", 0), ("daily_card_drops", "failed", None)]
    assert body["alert_email"] == {"enabled": False, "pending": 1, "retrying": 1, "failed": 1}
    assert "SMTPResponseException" not in str(body)                       # μόνο πλήθη, ποτέ σφάλματα του server


# ---------- ρόλοι ----------

@pytest.mark.parametrize("method, path, oncall_allowed", [
    ("get", ALERTS, True), ("get", "/api/v1/admin/system-status", True), ("get", "/api/v1/admin/me", True),
    ("get", "/api/v1/admin/participants", False), ("get", "/api/v1/admin/photo-suspensions", False),
    ("get", "/api/v1/admin/withdrawals", False),
    ("post", "/api/v1/admin/participants/00000000-0000-0000-0000-000000000000/deactivate", False),
    ("post", "/api/v1/admin/photo-suspensions/00000000-0000-0000-0000-000000000000/lift", False)])
def test_role_matrix(console, method, path, oncall_allowed):
    app, c = console
    r = getattr(c, method)(path, headers=admin_headers(app, "oncall"))
    if oncall_allowed:
        assert r.status_code == 200
    else:
        assert (r.status_code, r.json()["detail"]) == (403, "forbidden_role")
    assert getattr(c, method)(path, headers=admin_headers(app, "pi")).status_code in (200, 404)
