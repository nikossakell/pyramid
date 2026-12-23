"""Μήνυμα του παιδιού προς την ερευνητική ομάδα και αναγνωσμένο / μη αναγνωσμένο στην κονσόλα (Απόφαση 2026-12-14).

Το πλαίσιο υπάρχει μόνο μετά από μήνυμα υποστήριξης (κατηγορία high) και μόνο με τα αυτόματα alerts ανοιχτά: το
/ask δίνει help token (24 ώρες, μία αποστολή, μόνο για το ίδιο παιδί). Το κείμενο: μόνο στη σελίδα του alert, ποτέ
σε audit, email, χρονολόγιο ή λίστα· σβήνεται με την ανάκληση.
"""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utcnow
from app.core.security import create_help_token
from app.db.models import Alert, AlertEvent, AlertNotification, AuditLog, HelpMessage
from app.services import alert_notifications

from .conftest import LOCAL_CLIENT, add_participant, add_staff, admin_headers, build_app, login
from .test_risk_alerts import ASK, enabled_app

HELP = "/api/v1/me/help-message"
ALERTS = "/api/v1/admin/alerts"
SUPPORT_Q = "Θέλω να μην τρώω τίποτα"            # food_restriction (high) -> support
CHILD_TEXT = "Ντρέπομαι να το πω στη μαμά μου, μπορείτε να με βοηθήσετε;"


@pytest.fixture
def helpapp():
    app = enabled_app()
    with TestClient(app, client=LOCAL_CLIENT) as c:
        p, key = add_participant(app)
        yield app, c, p, login(c, key)
    app.state.engine.dispose()


def support_token(c, h) -> str:
    body = c.post(ASK, headers=h, json={"question": SUPPORT_Q}).json()
    assert body["kind"] == "support"
    return body["help_token"]


def rows(app, model):
    with app.state.sessionmaker() as s:
        out = s.query(model).all()
        s.expunge_all()
        return out


def secret(app) -> str:
    return app.state.settings.JWT_SECRET.get_secret_value()


# ---------- πότε εμφανίζεται το πλαίσιο ----------

def test_token_only_with_a_high_risk_support_message(helpapp):
    app, c, _, h = helpapp
    assert support_token(c, h)
    for q in ("Πώς να χάσω κιλά;", "Κάνω εμετό μετά το φαγητό", "Γιατί χρειάζομαι σίδηρο;"):
        assert "help_token" not in c.post(ASK, headers=h, json={"question": q}).json(), q


def test_endpoint_is_closed_without_auto_alerts():
    app = build_app()                                   # RISK_AUTO_ALERTS_ENABLED=false (προεπιλογή)
    with TestClient(app, client=LOCAL_CLIENT) as c:
        p, key = add_participant(app)
        token, _ = create_help_token(p.id, ["food_restriction"], secret(app), utcnow())
        assert c.post(HELP, headers=login(c, key), json={"token": token, "text": CHILD_TEXT}).status_code == 404
    assert rows(app, HelpMessage) == []
    app.state.engine.dispose()


# ---------- αποστολή ----------

def test_message_reaches_the_open_alert_without_text_anywhere_else(helpapp):
    app, c, p, h = helpapp
    token = support_token(c, h)
    r = c.post(HELP, headers=h, json={"token": token, "text": "  " + CHILD_TEXT + "  "})
    assert r.status_code == 201 and r.json() == {"sent": True}
    [alert] = rows(app, Alert)
    [msg] = rows(app, HelpMessage)
    assert (msg.alert_id, msg.participant_id, msg.text) == (alert.id, p.id, CHILD_TEXT)
    assert (alert.category, alert.severity, alert.blocks_feedback) == ("food_restriction", "high", True)
    events = [e.event for e in rows(app, AlertEvent)]
    assert events == ["created", "help_message"]
    assert sorted(n.kind for n in rows(app, AlertNotification)) == ["help_message", "new"]
    [sent] = [a for a in rows(app, AuditLog) if a.event == "help_message_sent"]
    assert sent.payload == {"alert_id": str(alert.id), "chars": len(CHILD_TEXT)}
    for a in rows(app, AuditLog):
        assert "Ντρέπομαι" not in str(a.payload)
    with app.state.sessionmaker() as db:
        for n in db.query(AlertNotification).all():
            subject, body = alert_notifications.compose(db, n)
            assert "Ντρέπομαι" not in subject + body


def test_one_message_per_token_and_only_for_the_same_child(helpapp):
    app, c, p, h = helpapp
    token = support_token(c, h)
    other, other_key = add_participant(app)
    assert c.post(HELP, headers=login(c, other_key), json={"token": token, "text": "x"}).status_code == 403
    assert c.post(HELP, headers=h, json={"token": token, "text": CHILD_TEXT}).status_code == 201
    assert c.post(HELP, headers=h, json={"token": token, "text": CHILD_TEXT}).status_code == 409
    assert len(rows(app, HelpMessage)) == 1


@pytest.mark.parametrize("token_of", ["garbage", "child_token", "medium_only", "expired"])
def test_bad_tokens_are_refused(helpapp, token_of):
    app, c, p, h = helpapp
    token = {"garbage": "abc.def.ghi",
             "child_token": h["Authorization"].split()[1],
             "medium_only": create_help_token(p.id, ["weight_control"], secret(app), utcnow())[0],
             "expired": create_help_token(p.id, ["self_harm"], secret(app), utcnow() - timedelta(hours=25))[0]}[token_of]
    r = c.post(HELP, headers=h, json={"token": token, "text": CHILD_TEXT})
    assert r.status_code == (410 if token_of == "expired" else 403)
    assert rows(app, HelpMessage) == []


def test_daily_limit_and_validation(helpapp):
    app, c, p, h = helpapp
    for _ in range(3):
        assert c.post(HELP, headers=h, json={"token": support_token(c, h), "text": "βοήθεια"}).status_code == 201
    assert c.post(HELP, headers=h, json={"token": support_token(c, h), "text": "βοήθεια"}).status_code == 429
    tok = support_token(c, h)
    assert c.post(HELP, headers=h, json={"token": tok, "text": "α" * 501}).status_code == 422
    assert c.post(HELP, headers=h, json={"token": tok, "text": ""}).status_code == 422
    assert len(rows(app, HelpMessage)) == 3
    assert len(rows(app, Alert)) == 1                         # ένα alert, όχι ένα ανά μήνυμα


def test_closed_alert_gets_a_new_high_alert(helpapp):
    app, c, p, h = helpapp
    token = support_token(c, h)
    [alert] = rows(app, Alert)
    c.post(f"{ALERTS}/{alert.id}/status", headers=admin_headers(app, "oncall"), json={"status": "closed"})
    assert c.post(HELP, headers=h, json={"token": token, "text": CHILD_TEXT}).status_code == 201
    new = [a for a in rows(app, Alert) if a.status == "new"]
    assert [(a.category, a.severity, a.source) for a in new] == [("food_restriction", "high", "auto")]
    assert rows(app, HelpMessage)[0].alert_id == new[0].id


def test_withdrawal_deletes_the_messages():
    app = enabled_app()
    with TestClient(app, client=LOCAL_CLIENT) as c:
        p, key = add_participant(app)
        h = login(c, key)
        c.post(HELP, headers=h, json={"token": support_token(c, h), "text": CHILD_TEXT})
        assert len(rows(app, HelpMessage)) == 1
        pi = admin_headers(app, "pi")
        assert c.post(f"/api/v1/admin/participants/{p.id}/withdraw", headers=pi).status_code == 200
    assert rows(app, HelpMessage) == [] and [a.participant_id for a in rows(app, Alert)] == [None]
    app.state.engine.dispose()


# ---------- κονσόλα: κείμενο μόνο στη σελίδα του alert, αναγνωσμένο / μη αναγνωσμένο ----------

def test_console_shows_the_message_only_on_the_alert_page_with_audit(helpapp):
    app, c, p, h = helpapp
    c.post(HELP, headers=h, json={"token": support_token(c, h), "text": CHILD_TEXT})
    staff, _ = add_staff(app, role="oncall")
    a = admin_headers(app, "oncall", staff=staff)
    [item] = c.get(ALERTS, headers=a).json()
    assert CHILD_TEXT not in str(item) and item["read"] is False and item["help_messages_count"] == 1
    detail = c.get(f"{ALERTS}/{item['id']}", headers=a).json()
    assert [m["text"] for m in detail["help_messages"]] == [CHILD_TEXT] and detail["read"] is True
    assert all("text" not in e for e in detail["events"])
    [viewed] = [r for r in rows(app, AuditLog) if r.event == "help_messages_viewed"]
    assert viewed.payload == {"alert_id": item["id"], "staff_id": str(staff.id), "count": 1}


def test_read_is_per_account_and_new_activity_makes_it_unread(helpapp):
    app, c, p, h = helpapp
    support_token(c, h)
    s1, _ = add_staff(app, role="oncall")
    s2, _ = add_staff(app, role="pi")
    a1, a2 = admin_headers(app, "oncall", staff=s1), admin_headers(app, "pi", staff=s2)
    [item] = c.get(ALERTS, headers=a1).json()
    c.get(f"{ALERTS}/{item['id']}", headers=a1)
    assert c.get(ALERTS, headers=a1).json()[0]["read"] is True
    assert c.get(ALERTS, headers=a2).json()[0]["read"] is False          # ο άλλος λογαριασμός δεν το άνοιξε
    c.post(f"{ALERTS}/{item['id']}/status", headers=a1, json={"status": "in_progress", "note": "πήρα τηλέφωνο"})
    assert c.get(ALERTS, headers=a1).json()[0]["read"] is True           # δική μου ενέργεια: μένει αναγνωσμένο
    c.post(f"{ALERTS}/{item['id']}/unread", headers=a1)
    assert c.get(ALERTS, headers=a1).json()[0]["read"] is False
    c.get(f"{ALERTS}/{item['id']}", headers=a1)
    c.post(HELP, headers=h, json={"token": support_token(c, h), "text": CHILD_TEXT})   # νέο σήμα + μήνυμα
    assert c.get(ALERTS, headers=a1).json()[0]["read"] is False
    assert c.post(f"{ALERTS}/00000000-0000-0000-0000-000000000000/unread", headers=a1).status_code == 404
