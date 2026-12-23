"""Ανάκληση συγκατάθεσης = διαγραφή λογαριασμού (Απόφαση 2026-12-13, σημείο 1· από 2026-12-22 μόνο από την κονσόλα):
POST /admin/participants/{id}/withdraw (pi), GET /admin/withdrawals, scripts/apply_withdrawals.py, μετάβαση 007."""
import importlib.util
import sqlite3
import uuid
from datetime import date

import pytest
from alembic import command
from sqlalchemy import func, select

from app.db.models import (Alert, AlertEvent, AuditLog, CardDrop, DayStatus, FeedbackRecord, Meal, MealItem, Participant,
                           Withdrawal)
from app.services import alert_service, withdrawal_service

from .conftest import add_participant, admin_headers, login
from .test_cards_admin import add_day
from .test_cli_alembic import ROOT, alembic_config

ME, LOGIN = "/api/v1/me", "/api/v1/auth/login"


def withdraw_url(pid) -> str:
    return f"/api/v1/admin/participants/{pid}/withdraw"
DAY = date(2026, 11, 9)
STUDY = {"meals": Meal.participant_id, "day_status": DayStatus.participant_id,
         "feedback_records": FeedbackRecord.participant_id, "card_drops": CardDrop.participant_id}


def fill(db, pid) -> uuid.UUID:
    """Γραμμές σε κάθε πίνακα της μελέτης (και ένα τρόφιμο soft-deleted) και ένα alert με χρονολόγιο."""
    add_day(db, pid, DAY)
    meal = db.scalar(select(Meal).where(Meal.participant_id == pid))
    meal.items[0].deleted_at = meal.created_at
    db.add(FeedbackRecord(participant_id=pid, as_of=DAY, engine_audit={}, presented=[]))
    db.add(CardDrop(participant_id=pid, day=DAY, rule_id="r1", rule_version="1", tier="common", reason="x"))
    alert = alert_service.create_alert(db, pid, "safety", "x_test")
    alert_service.set_status(db, alert, "in_progress")
    db.commit()
    return alert.id


def counts(db, pid) -> dict[str, int]:
    out = {name: db.scalar(select(func.count()).where(col == pid)) for name, col in STUDY.items()}
    out["meal_items"] = db.scalar(select(func.count(MealItem.id)).join(Meal, Meal.id == MealItem.meal_id)
                                  .where(Meal.participant_id == pid))
    out["participants"] = db.scalar(select(func.count()).where(Participant.id == pid))
    out["alerts"] = db.scalar(select(func.count()).where(Alert.participant_id == pid))
    return out


def events(db, pid) -> list[str]:
    return list(db.scalars(select(AuditLog.event).where(AuditLog.participant_id == pid).order_by(AuditLog.id)))


@pytest.fixture
def two(app, client, db):
    """Δύο παιδιά με δεδομένα· το πρώτο θα ανακαλέσει."""
    p, key = add_participant(app)
    other, other_key = add_participant(app)
    alert_id = fill(db, p.id)
    fill(db, other.id)
    return p, key, login(client, key), other, other_key, alert_id


# ---------- η εφαρμογή του παιδιού δεν έχει πια ανάκληση (2026-12-22)

def test_the_child_cannot_withdraw(client, db, two):
    p, key, headers, *_ = two
    before = counts(db, p.id)
    assert client.post("/api/v1/me/withdraw", json={"access_key": key}, headers=headers).status_code in (404, 405)
    db.expire_all()
    assert counts(db, p.id) == before and db.scalar(select(func.count()).select_from(Withdrawal)) == 0


# ---------- μόνο ο ρόλος pi, με token κονσόλας

def test_only_pi_can_withdraw(app, client, db, two):
    p, _, headers, *_ = two
    assert client.post(withdraw_url(p.id)).status_code == 401
    assert client.post(withdraw_url(p.id), headers=headers).status_code == 401          # token παιδιού
    assert client.post(withdraw_url(p.id), headers=admin_headers(app, "oncall")).status_code == 403
    db.expire_all()
    assert counts(db, p.id)["participants"] == 1 and db.scalar(select(func.count()).select_from(Withdrawal)) == 0


def test_unknown_or_malformed_code(admin, client):
    r = client.post(withdraw_url(uuid.uuid4()), headers=admin)
    assert r.status_code == 404 and r.json() == {"detail": "not_found"}
    assert client.post(withdraw_url("not-a-code"), headers=admin).status_code == 422


# ---------- διαγραφή

def test_withdraw_deletes_everything_of_that_child_only(admin, client, db, two):
    p, key, headers, other, _, alert_id = two
    other_before = counts(db, other.id)
    old_events = events(db, p.id)
    n_events = db.scalar(select(func.count()).select_from(AlertEvent))
    r = client.post(withdraw_url(p.id), headers=admin)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"participant_id", "withdrawn_at"} and body["participant_id"] == str(p.id)
    assert body["withdrawn_at"].endswith("Z")
    db.expire_all()
    assert counts(db, p.id) == {"meals": 0, "day_status": 0, "feedback_records": 0, "card_drops": 0, "meal_items": 0,
                                "participants": 0, "alerts": 0}
    assert counts(db, other.id) == other_before                                       # ο άλλος δεν αγγίζεται
    # audit: append-only, τίποτα δεν σβήστηκε· ένα consent_withdrawn με μόνο το staff_id (λογοδοσία)
    assert events(db, p.id) == old_events + ["consent_withdrawn"]
    row = db.scalar(select(AuditLog).where(AuditLog.event == "consent_withdrawn"))
    assert row.participant_id == p.id and set(row.payload) == {"staff_id"}
    # withdrawals: μόνο κωδικός και χρόνος
    w = db.scalar(select(Withdrawal))
    assert w.participant_id == p.id and w.withdrawn_at is not None
    # alert: μένει, χωρίς κωδικό· το χρονολόγιο μένει όπως ήταν
    alert = db.get(Alert, alert_id)
    assert alert is not None and alert.participant_id is None and alert.kind == "safety"
    assert db.scalar(select(func.count()).select_from(AlertEvent)) == n_events


def test_second_withdraw_is_409(admin, client, two):
    p, *_ = two
    assert client.post(withdraw_url(p.id), headers=admin).status_code == 200
    r = client.post(withdraw_url(p.id), headers=admin)
    assert r.status_code == 409 and r.json() == {"detail": "already_withdrawn"}


def test_all_tokens_are_revoked_and_the_key_no_longer_logs_in(admin, client, two):
    p, key, headers, *_ = two
    second = login(client, key)                                    # και ένα δεύτερο token (άλλη συσκευή)
    assert client.post(withdraw_url(p.id), headers=admin).status_code == 200
    for h in (headers, second):
        r = client.get(ME, headers=h)
        assert r.status_code == 401 and r.json() == {"detail": "not_authenticated"}
    old = client.post(LOGIN, json={"access_key": key})
    unknown = client.post(LOGIN, json={"access_key": "0000-0000-0000"})
    assert old.status_code == unknown.status_code == 401 and old.json() == unknown.json()


def test_admin_alerts_show_the_unlinked_alert(admin, client, two):
    p, *_ = two
    assert client.post(withdraw_url(p.id), headers=admin).status_code == 200
    alerts = client.get("/api/v1/admin/alerts", headers=admin).json()
    assert sorted(a["participant_id"] is None for a in alerts) == [False, True]


def test_admin_withdrawals_lists_only_pseudonym_and_date(admin, client, two):
    p, *_ = two
    assert client.get("/api/v1/admin/withdrawals", headers=admin).json() == []
    assert client.post(withdraw_url(p.id), headers=admin).status_code == 200
    rows = client.get("/api/v1/admin/withdrawals", headers=admin).json()
    assert len(rows) == 1 and set(rows[0]) == {"participant_id", "withdrawn_at"}
    assert rows[0]["participant_id"] == str(p.id) and rows[0]["withdrawn_at"].endswith("Z")
    assert client.get("/api/v1/admin/withdrawals").status_code == 401
    assert client.get("/api/v1/admin/participants", headers=admin).json()[0]["participant_id"] != str(p.id)


# ---------- επαναφορά backup: scripts/apply_withdrawals.py

def _script():
    spec = importlib.util.spec_from_file_location("apply_withdrawals", ROOT / "scripts" / "apply_withdrawals.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _restore(db, pid):
    """Ό,τι θα έφερνε πίσω ένα backup πριν από την ανάκληση: ο συμμετέχων και τα δεδομένα του, με τον ίδιο κωδικό."""
    db.add(Participant(id=pid, key_hmac=pid.hex * 2, sex="F", age_years_at_enrollment=12, arm="intervention",
                       enrollment_date=DAY))
    db.flush()
    fill(db, pid)


def test_reapply_is_idempotent(admin, client, db, two):
    p, key, headers, other, *_ = two
    assert client.post(withdraw_url(p.id), headers=admin).status_code == 200
    _restore(db, p.id)
    assert counts(db, p.id)["meals"] == 1
    first = withdrawal_service.reapply(db)
    db.commit()
    assert first[p.id]["participants"] == 1 and first[p.id]["meal_items"] == 4 and first[p.id]["alerts_unlinked"] == 1
    assert counts(db, p.id) == dict.fromkeys(counts(db, p.id), 0)
    second = withdrawal_service.reapply(db)
    db.commit()
    assert all(v == 0 for v in second[p.id].values())
    assert counts(db, other.id)["participants"] == 1


def test_apply_withdrawals_script(tmp_path, capsys):
    url = f"sqlite:///{tmp_path / 'restored.db'}"
    command.upgrade(alembic_config(url), "head")
    from app.db.session import make_engine, make_sessionmaker
    engine = make_engine(url)
    pid, listed_only = uuid.uuid4(), uuid.uuid4()
    with make_sessionmaker(engine)() as db:
        _restore(db, pid)
        _restore(db, listed_only)          # backup πιο παλιό και από τη γραμμή του withdrawals
        db.add(Withdrawal(participant_id=pid, withdrawn_at=DAY))
        db.commit()
    ids = tmp_path / "withdrawals.csv"
    ids.write_text(f"participant_id,withdrawn_at\n{listed_only},2026-12-01T10:00:00+00:00\n\n", encoding="utf-8")
    script = _script()
    assert script.main(["--ids-file", str(ids)], url=url) == 0
    out = capsys.readouterr().out
    assert "2 withdrawn participant(s) (1 added from --ids-file)" in out and "18 row(s) deleted, 2 alert(s) unlinked" in out
    assert script.main(["--ids-file", str(ids)], url=url) == 0                      # δεύτερη φορά: τίποτα
    assert "(0 added from --ids-file); 0 row(s) deleted, 0 alert(s) unlinked" in capsys.readouterr().out
    with make_sessionmaker(engine)() as db:
        assert db.scalar(select(func.count()).select_from(Participant)) == 0
        assert db.scalar(select(func.count()).select_from(Withdrawal)) == 2
        assert db.scalar(select(func.count()).select_from(AuditLog)) > 0          # audit: δεν αγγίζεται
    engine.dispose()


def test_apply_withdrawals_needs_a_database(capsys, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert _script().main([]) == 2 and "DATABASE_URL" in capsys.readouterr().err


# ---------- μετάβαση 007 σε βάση με alert

def test_migration_007_keeps_alerts_and_their_append_only_timeline(tmp_path):
    db_file = tmp_path / "old.db"
    cfg = alembic_config(f"sqlite:///{db_file}")
    command.upgrade(cfg, "006")
    con = sqlite3.connect(db_file)
    pid, aid = "1" * 32, "2" * 32
    con.execute("INSERT INTO participants (id, key_hmac, sex, age_years_at_enrollment, enrollment_date, arm, active, "
                "token_version, created_at) VALUES (?, 'h', 'F', 12, '2026-11-02', 'intervention', 1, 0, '2026-11-02')",
                (pid,))
    con.execute("INSERT INTO alerts (id, participant_id, kind, category, status, created_at, updated_at) VALUES "
                "(?, ?, 'safety', 'x', 'new', '2026-11-03', '2026-11-03')", (aid, pid))
    con.execute("INSERT INTO alert_events (alert_id, event, to_status, at) VALUES (?, 'created', 'new', '2026-11-03')",
                (aid,))
    con.commit()
    con.close()
    command.upgrade(cfg, "head")
    command.check(cfg)
    con = sqlite3.connect(db_file)
    assert con.execute("SELECT count(*) FROM alert_events").fetchone() == (1,)
    con.execute("UPDATE alerts SET participant_id = NULL")                         # επιτρέπεται πλέον
    con.commit()
    with pytest.raises(sqlite3.IntegrityError, match="alert_events is append-only"):
        con.execute("DELETE FROM alert_events")
    indexes = {r[1] for r in con.execute("PRAGMA index_list(audit_log)")}
    assert "ix_audit_log_participant_event_ts" in indexes
    con.close()
