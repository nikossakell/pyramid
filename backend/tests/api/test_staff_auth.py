"""Κονσόλα, βήμα 1 (Απόφαση 2026-12-13, docs/admin_console.md): λογαριασμοί προσωπικού με κλειδί + υποχρεωτικό TOTP.

Μόνο παραγόμενα fixtures (FIXTURE_TOTP_SECRET, τυχαία κλειδιά): κανένας πραγματικός λογαριασμός ή μυστικό.
"""
import importlib.util
import logging
import statistics
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyotp
import pytest
from fastapi.testclient import TestClient

from app.core.clock import utcnow
from app.core.security import create_access_token, create_mfa_token
from app.db.models import AuditLog, Staff

from .conftest import FIXTURE_TOTP_SECRET, LOCAL_CLIENT, SECRETS, add_participant, add_staff, admin_headers

ROOT = Path(__file__).resolve().parents[3]
LOGIN = "/api/v1/auth/login"
TOTP = "/api/v1/auth/staff/totp"
INVALID = {"detail": "invalid_credentials"}


class Clock:
    """Ρολόι της εφαρμογής που προχωρά μόνο όταν το ζητά το test (βήματα TOTP των 30 s)."""

    def __init__(self, now: datetime):
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock(app):
    c = Clock(utcnow().replace(microsecond=0))
    app.state.clock = c
    return c


def code_at(when: datetime, secret: str = FIXTURE_TOTP_SECRET) -> str:
    return pyotp.TOTP(secret).at(when)


def step1(client, key: str) -> str:
    r = client.post(LOGIN, json={"access_key": key})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mfa_required"] is True and set(body) == {"mfa_required", "mfa_token", "expires_in"}
    assert body["expires_in"] == 300
    return body["mfa_token"]


def staff_row(app, staff_id) -> Staff:
    with app.state.sessionmaker() as s:
        row = s.get(Staff, staff_id)
        s.expunge(row)
        return row


def events(db, *names) -> list[AuditLog]:
    db.expire_all()
    return db.query(AuditLog).filter(AuditLog.event.in_(names)).order_by(AuditLog.id).all()


# ---------- πλήρης ροή ----------

def test_full_flow_gives_an_admin_token_with_role(app, client, clock, db):
    staff, key = add_staff(app, role="oncall")
    mfa = step1(client, key)
    r = client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now)})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["role"] == "oncall" and body["token_type"] == "bearer" and body["expires_in"] == 30 * 60
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/api/v1/admin/alerts", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/system-status", headers=headers).status_code == 200
    assert [(e.event, e.participant_id, e.payload) for e in events(db, "staff_login_key_ok", "staff_login_ok")] == [
        ("staff_login_key_ok", None, {"staff_id": str(staff.id)}), ("staff_login_ok", None, {"staff_id": str(staff.id)})]


def test_admin_token_ttl_follows_the_setting(app, client, clock):
    app.state.settings = app.state.settings.model_copy(update={"ADMIN_TOKEN_TTL_MINUTES": 10})
    _, key = add_staff(app)
    r = client.post(TOTP, json={"mfa_token": step1(client, key), "code": code_at(clock.now)})
    assert r.json()["expires_in"] == 600


def test_participant_login_is_unchanged(client, child):
    _, key, _ = child
    body = client.post(LOGIN, json={"access_key": key}).json()
    assert set(body) == {"access_token", "token_type", "expires_in"}


# ---------- λάθος, επανάληψη, λήξη, κλείδωμα ----------

def test_wrong_code_is_refused_and_counted(app, client, clock, db):
    staff, key = add_staff(app)
    mfa = step1(client, key)
    for bad in ("000000", "12345", "abcdef", ""):
        r = client.post(TOTP, json={"mfa_token": mfa, "code": bad})
        assert (r.status_code, r.json()) == (401, {"detail": "invalid_code"})
    assert staff_row(app, staff.id).failed_attempts == 4
    assert [e.payload["attempt"] for e in events(db, "staff_totp_failed")] == [1, 2, 3, 4]
    ok = client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now)})      # το ίδιο mfa_token, σωστός κωδικός
    assert ok.status_code == 200 and staff_row(app, staff.id).failed_attempts == 0


def test_neighbouring_steps_are_accepted_but_not_two_steps_away(app, client, clock):
    _, key = add_staff(app)
    mfa = step1(client, key)
    assert client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now - timedelta(seconds=60))}).status_code == 401
    assert client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now + timedelta(seconds=60))}).status_code == 401
    assert client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now - timedelta(seconds=30))}).status_code == 200


def test_replayed_code_is_refused(app, client, clock):
    _, key = add_staff(app)
    code = code_at(clock.now)
    assert client.post(TOTP, json={"mfa_token": step1(client, key), "code": code}).status_code == 200
    clock.advance(5)                                                     # ίδιο βήμα των 30 s
    r = client.post(TOTP, json={"mfa_token": step1(client, key), "code": code})
    assert (r.status_code, r.json()) == (401, {"detail": "invalid_code"})
    older = code_at(clock.now - timedelta(seconds=30))                   # παλαιότερο βήμα: επίσης επανάληψη
    assert client.post(TOTP, json={"mfa_token": step1(client, key), "code": older}).status_code == 401
    clock.advance(30)
    assert client.post(TOTP, json={"mfa_token": step1(client, key), "code": code_at(clock.now)}).status_code == 200


def test_mfa_token_is_single_use(app, client, clock):
    _, key = add_staff(app)
    mfa = step1(client, key)
    assert client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now)}).status_code == 200
    clock.advance(30)
    r = client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now)})
    assert (r.status_code, r.json()) == (401, {"detail": "mfa_expired"})


def test_expired_or_foreign_mfa_token_goes_back_to_the_key(app, client, clock, child):
    staff, _ = add_staff(app)
    secret = SECRETS["JWT_SECRET"]
    old, _, _ = create_mfa_token(staff.id, secret, utcnow() - timedelta(minutes=6))          # έληξε (5 λεπτά)
    child_token = child[2]["Authorization"].split()[1]
    admin_token = admin_headers(app)["Authorization"].split()[1]
    forged, _, _ = create_mfa_token(staff.id, "x" * 40, utcnow())                            # άλλο μυστικό
    for token in (old, child_token, admin_token, forged, "garbage"):
        r = client.post(TOTP, json={"mfa_token": token, "code": code_at(clock.now)})
        assert (r.status_code, r.json()) == (401, {"detail": "mfa_expired"}), token


def test_five_wrong_codes_lock_for_fifteen_minutes(app, client, clock, db):
    staff, key = add_staff(app)
    mfa = step1(client, key)
    for _ in range(4):
        assert client.post(TOTP, json={"mfa_token": mfa, "code": "000000"}).status_code == 401
    r = client.post(TOTP, json={"mfa_token": mfa, "code": "000000"})
    assert (r.status_code, r.json(), r.headers["Retry-After"]) == (429, {"detail": "staff_locked"}, "900")
    assert [e.payload for e in events(db, "staff_locked")] == [{"staff_id": str(staff.id), "minutes": 15}]
    r = client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now)})             # σωστός κωδικός, κλειδωμένος
    assert r.status_code == 429
    assert client.post(LOGIN, json={"access_key": key}).json() == INVALID               # το βήμα 1 δίνει το γενικό 401
    clock.advance(15 * 60 + 1)
    mfa = step1(client, key)
    assert client.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now)}).status_code == 200


# ---------- ίδιο 401 με το λάθος κλειδί ----------

def _assert_same_as_unknown_key(client, key, unknown):
    a = client.post(LOGIN, json={"access_key": key})
    b = client.post(LOGIN, json={"access_key": unknown})
    assert (a.status_code, a.json()) == (b.status_code, b.json()) == (401, INVALID)
    assert set(a.headers) == set(b.headers)


def test_staff_key_from_outside_the_allowed_networks_looks_like_a_wrong_key(app, db):
    staff, key = add_staff(app)
    _, unknown = add_staff(app, label="other")
    with app.state.sessionmaker() as s:                      # «άγνωστο» κλειδί με σωστή μορφή
        s.query(Staff).filter_by(label="other").delete()
        s.commit()
    with TestClient(app, client=("10.9.8.7", 4444)) as outside:
        _assert_same_as_unknown_key(outside, key, unknown)
        timings = {"staff": [], "unknown": []}
        for _ in range(7):
            for name, k in (("staff", key), ("unknown", unknown)):
                t0 = time.perf_counter()
                outside.post(LOGIN, json={"access_key": k})
                timings[name].append(time.perf_counter() - t0)
    a, b = statistics.median(timings["staff"]), statistics.median(timings["unknown"])
    assert max(a, b) / min(a, b) < 10, timings                # ίδια τάξη μεγέθους
    assert [e.payload["reason"] for e in events(db, "staff_login_denied")][0] == "network"
    assert not events(db, "staff_login_key_ok")


@pytest.mark.parametrize("state", ["inactive", "locked"])
def test_disabled_or_locked_staff_looks_like_a_wrong_key(app, client, db, state):
    staff, key = add_staff(app, active=state != "inactive")
    if state == "locked":
        with app.state.sessionmaker() as s:
            s.get(Staff, staff.id).locked_until = utcnow() + timedelta(minutes=5)
            s.commit()
    _assert_same_as_unknown_key(client, key, "ABCD-EFGH-JKMN-PQRS-TVWX-YZ01-2345")
    assert events(db, "staff_login_denied")[0].payload == {"staff_id": str(staff.id), "reason": state}


def test_staff_failures_count_in_the_ip_limiter(app):
    app.state.settings = app.state.settings.model_copy(update={"LOGIN_MAX_FAILURES": 2})
    from app.services.auth_service import LoginLimiter
    app.state.login_limiter = LoginLimiter(2, timedelta(minutes=15))
    _, key = add_staff(app)
    with TestClient(app, client=("10.9.8.7", 4444)) as outside:
        assert outside.post(LOGIN, json={"access_key": key}).status_code == 401
        assert outside.post(LOGIN, json={"access_key": key}).status_code == 401
        assert outside.post(LOGIN, json={"access_key": key}).status_code == 429


def test_without_staff_totp_key_no_staff_can_log_in(app, client, db):
    _, key = add_staff(app)
    app.state.settings = app.state.settings.model_copy(update={"STAFF_TOTP_KEY": None})
    assert client.post(LOGIN, json={"access_key": key}).json() == INVALID
    assert events(db, "staff_login_denied")[0].payload["reason"] == "not_configured"


def test_totp_step_from_outside_the_networks_is_refused(app, client, clock):
    _, key = add_staff(app)
    mfa = step1(client, key)
    with TestClient(app, client=("10.9.8.7", 4444)) as outside:
        r = outside.post(TOTP, json={"mfa_token": mfa, "code": code_at(clock.now)})
    assert (r.status_code, r.json()) == (401, {"detail": "mfa_expired"})


# ---------- διαχωρισμός tokens και ρόλοι ----------

ONCALL_OK = [("get", "/api/v1/admin/alerts"), ("get", "/api/v1/admin/system-status")]
PI_ONLY = [("get", "/api/v1/admin/participants"),
           ("get", "/api/v1/admin/withdrawals"),
           ("post", "/api/v1/admin/participants/00000000-0000-0000-0000-000000000000/deactivate"),
           ("post", "/api/v1/admin/participants/00000000-0000-0000-0000-000000000000/withdraw")]


def test_roles(app, client):
    oncall, pi = admin_headers(app, "oncall"), admin_headers(app, "pi")
    for method, url in ONCALL_OK:
        assert getattr(client, method)(url, headers=oncall).status_code == 200, url
        assert getattr(client, method)(url, headers=pi).status_code == 200, url
    for method, url in PI_ONLY:
        r = getattr(client, method)(url, headers=oncall)
        assert (r.status_code, r.json()) == (403, {"detail": "forbidden_role"}), url
        assert getattr(client, method)(url, headers=pi).status_code in (200, 404), url


def test_role_comes_from_the_database_not_the_token(app, client):
    staff, _ = add_staff(app, role="oncall")
    from app.core.security import create_admin_token
    token, _ = create_admin_token(staff.id, "pi", SECRETS["JWT_SECRET"], 30, utcnow())     # λέει pi, είναι oncall
    r = client.get("/api/v1/admin/participants", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


def test_child_token_is_refused_on_admin_and_admin_token_on_child_endpoints(app, client, child):
    _, _, child_headers = child
    admin = admin_headers(app)
    for url in ("/api/v1/admin/alerts", "/api/v1/admin/system-status", "/api/v1/admin/participants"):
        assert client.get(url, headers=child_headers).status_code == 401, url
    for url in ("/api/v1/me", "/api/v1/meals", "/api/v1/cards", "/api/v1/feedback/today"):
        assert client.get(url, headers=admin).status_code == 401, url


def test_mfa_token_is_not_an_admin_token(app, client):
    staff, key = add_staff(app)
    mfa = step1(client, key)
    assert client.get("/api/v1/admin/alerts", headers={"Authorization": f"Bearer {mfa}"}).status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {mfa}"}).status_code == 401


def test_child_token_signed_like_admin_without_audience_is_refused(app, client, child):
    p, _, _ = child
    token, _ = create_access_token(p.id, 0, SECRETS["JWT_SECRET"], 30, utcnow())
    assert client.get("/api/v1/admin/alerts", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_admin_endpoints_refuse_other_networks_even_with_a_valid_token(app):
    headers = admin_headers(app)
    with TestClient(app, client=("10.9.8.7", 4444)) as outside:
        r = outside.get("/api/v1/admin/alerts", headers=headers)
    assert (r.status_code, r.json()) == (403, {"detail": "forbidden"})


def test_disabled_staff_token_stops_working(app, client):
    staff, _ = add_staff(app)
    from app.core.security import create_admin_token
    token, _ = create_admin_token(staff.id, "pi", SECRETS["JWT_SECRET"], 30, utcnow())
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/admin/alerts", headers=headers).status_code == 200
    with app.state.sessionmaker() as s:
        s.get(Staff, staff.id).active = False
        s.commit()
    assert client.get("/api/v1/admin/alerts", headers=headers).status_code == 401


def test_staff_never_appear_among_participants(app, client):
    add_staff(app)
    add_participant(app)
    rows = client.get("/api/v1/admin/participants", headers=admin_headers(app)).json()
    assert len(rows) == 1


def test_admin_actions_record_the_staff_id(app, client, child, db):
    p, _, _ = child
    staff, _ = add_staff(app, role="pi")
    from app.core.security import create_admin_token
    token, _ = create_admin_token(staff.id, "pi", SECRETS["JWT_SECRET"], 30, utcnow())
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/admin/withdrawals", headers=headers).status_code == 200
    assert client.post(f"/api/v1/admin/participants/{p.id}/deactivate", headers=headers).status_code == 200
    rows = events(db, "withdrawals_viewed", "participant_deactivated")
    assert [(e.event, e.payload["staff_id"]) for e in rows] == [("withdrawals_viewed", str(staff.id)),
                                                               ("participant_deactivated", str(staff.id))]


# ---------- CLI: scripts/staff.py ----------

def _load_cli():
    spec = importlib.util.spec_from_file_location("staff_cli", ROOT / "scripts" / "staff.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def cli(monkeypatch):
    module = _load_cli()
    monkeypatch.setattr(module.staff_service, "new_totp_secret", lambda: FIXTURE_TOTP_SECRET)
    return module


def _run(cli, app, argv, codes=(), now=None):
    printed: list[str] = []
    answers = iter(codes)
    t = now or utcnow()
    rc = cli.main(argv, settings=_file_settings(app), out=printed.append, ask=lambda _prompt: next(answers),
                  now=lambda: t)
    return rc, "\n".join(printed)


def _file_settings(app):
    return app.state.settings


@pytest.fixture
def file_app(tmp_path):
    """Η CLI ανοίγει δική της σύνδεση: βάση SQLite σε αρχείο, κοινή με την εφαρμογή."""
    from .conftest import build_app
    application = build_app(seed_foods=False, DATABASE_URL=f"sqlite:///{tmp_path / 'staff.db'}")
    yield application
    application.state.engine.dispose()


def test_cli_create_enrols_and_activates_only_after_a_valid_code(cli, file_app, caplog):
    caplog.set_level(logging.DEBUG)
    now = utcnow()
    rc, out = _run(cli, file_app, ["create", "--label", "pi", "--role", "pi"], codes=["000000", code_at(now)], now=now)
    assert rc == 0, out
    key = next(line.split()[-1] for line in out.splitlines() if line.startswith("access_key:"))
    assert "otpauth://totp/PYRAMID:pi?secret=" in out and "Ο κωδικός δεν επαληθεύτηκε" in out
    with file_app.state.sessionmaker() as s:
        staff = s.query(Staff).one()
        assert (staff.label, staff.role, staff.active) == ("pi", "pi", True)
        assert FIXTURE_TOTP_SECRET not in staff.totp_secret_enc and key not in staff.key_hmac
        assert [a.event for a in s.query(AuditLog)] == ["staff_created"]
    with TestClient(file_app, client=LOCAL_CLIENT) as client:
        mfa = step1(client, key)
        later = now + timedelta(seconds=30)                     # το βήμα της εγγραφής δεν ξαναγίνεται δεκτό
        file_app.state.clock = lambda: later
        r = client.post(TOTP, json={"mfa_token": mfa, "code": code_at(later)})
        assert r.status_code == 200 and r.json()["role"] == "pi"
    assert FIXTURE_TOTP_SECRET not in caplog.text and key not in caplog.text and r.json()["access_token"] not in caplog.text


def test_cli_create_writes_nothing_without_a_valid_code(cli, file_app):
    rc, out = _run(cli, file_app, ["create", "--label", "oncall-1", "--role", "oncall"], codes=["1"] * 3)
    assert rc == 1 and "ΔΕΝ δημιουργήθηκε" in out
    with file_app.state.sessionmaker() as s:
        assert s.query(Staff).count() == 0 and s.query(AuditLog).count() == 0


def test_cli_reset_totp_disable_and_list(cli, file_app, monkeypatch):
    now = utcnow()
    assert _run(cli, file_app, ["create", "--label", "oncall-1", "--role", "oncall"], codes=[code_at(now)], now=now)[0] == 0
    with file_app.state.sessionmaker() as s:
        staff = s.query(Staff).one()
        staff.locked_until, staff.failed_attempts = now + timedelta(minutes=10), 3
        old_enc = staff.totp_secret_enc
        s.commit()
    _, listing = _run(cli, file_app, ["list"], now=now)
    assert "oncall-1" in listing and "yes" in listing.splitlines()[1].split()[-1]
    other = pyotp.random_base32()
    monkeypatch.setattr(cli.staff_service, "new_totp_secret", lambda: other)
    later = now + timedelta(seconds=60)
    rc, out = _run(cli, file_app, ["reset-totp", "--label", "oncall-1"], codes=[code_at(later, other)], now=later)
    assert rc == 0, out
    with file_app.state.sessionmaker() as s:
        staff = s.query(Staff).one()
        assert staff.totp_secret_enc != old_enc and staff.locked_until is None and staff.failed_attempts == 0
    assert _run(cli, file_app, ["disable", "--label", "oncall-1"])[0] == 0
    with file_app.state.sessionmaker() as s:
        assert s.query(Staff).one().active is False
        assert [a.event for a in s.query(AuditLog).order_by(AuditLog.id)] == ["staff_created", "staff_totp_reset",
                                                                            "staff_disabled"]
    _, listing = _run(cli, file_app, ["list"])
    assert FIXTURE_TOTP_SECRET not in listing and other not in listing and "totp" not in listing.lower()


@pytest.mark.parametrize("label", ["Νίκος", "a b", "x" * 33, ""])
def test_cli_labels_are_short_ascii_pseudonyms(cli, file_app, label):
    with pytest.raises(SystemExit):
        _run(cli, file_app, ["create", "--label", label, "--role", "pi"])


def test_cli_refuses_without_staff_totp_key(cli, file_app):
    file_app.state.settings = file_app.state.settings.model_copy(update={"STAFF_TOTP_KEY": None})
    assert _run(cli, file_app, ["create", "--label", "pi", "--role", "pi"])[0] == 2


# ---------- κανένα μυστικό σε log ή audit ----------

def test_no_secret_in_logs_or_audit(app, client, clock, db, caplog):
    caplog.set_level(logging.DEBUG)
    staff, key = add_staff(app)
    mfa = step1(client, key)
    client.post(TOTP, json={"mfa_token": mfa, "code": "999999"})
    code = code_at(clock.now)
    token = client.post(TOTP, json={"mfa_token": mfa, "code": code}).json()["access_token"]
    client.get("/api/v1/admin/alerts", headers={"Authorization": f"Bearer {token}"})
    dump = caplog.text + "".join(repr(a.payload) for a in db.query(AuditLog))
    for secret in (key, key.replace("-", ""), FIXTURE_TOTP_SECRET, mfa, token, code, SECRETS["STAFF_TOTP_KEY"],
                   staff_row(app, staff.id).totp_secret_enc):
        assert secret not in dump
    assert "staff" not in {r.name for r in caplog.records if "secret" in r.getMessage().lower()}


def test_totp_secret_is_encrypted_at_rest(app):
    staff, _ = add_staff(app)
    row = staff_row(app, staff.id)
    assert FIXTURE_TOTP_SECRET not in row.totp_secret_enc and row.totp_secret_enc.startswith("gAAAA")   # Fernet
    from app.services.staff_service import decrypt_secret
    assert decrypt_secret(app.state.settings, row.totp_secret_enc) == FIXTURE_TOTP_SECRET
    other = app.state.settings.model_copy(update={"STAFF_TOTP_KEY": None})
    assert decrypt_secret(other, row.totp_secret_enc) is None


def test_utc_clock_helper_is_timezone_aware():
    assert Clock(datetime(2026, 12, 13, tzinfo=timezone.utc))().tzinfo is not None
