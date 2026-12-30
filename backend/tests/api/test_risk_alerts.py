"""Αυτόματα alerts κινδύνου (Απόφαση 2026-12-13, docs/decisions/2026-12-13_admin_console.txt, σημεία 1-3).

Ίδιος έλεγχος για /ask και /meals/text (data/risk_lexicon.json), μόνο με RISK_AUTO_ALERTS_ENABLED. high -> alert με την
πρώτη εμφάνιση (κρατά την ανατροφοδότηση)· medium -> alert στο κατώφλι του παραθύρου (δεν την κρατά, εκτός αν
κλιμακωθεί)· ανοιχτό alert ίδιου κωδικού + κατηγορίας -> repeat_signal. Κανένα κείμενο πουθενά.
"""
import json
import logging
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from ai_pipeline.rag.rag_qa import RagQA
from ai_pipeline.safety.risk_lexicon import ROUTES, classify, default_risk_lexicon, load_risk_lexicon
from ai_pipeline.text.krikri_client import ScriptedClient
from app.core.clock import utcnow
from app.db.models import Alert, AlertEvent, AuditLog
from app.services.ask_service import AskService
from tests.fakes_rag import FakeRetriever

from .conftest import LOCAL_CLIENT, add_participant, admin_headers, build_app, login
from .test_feedback import FEEDBACK, log_days

TEXT = "/api/v1/meals/text"
ASK = "/api/v1/ask"
HIGH_TEXT = "Θα μείνω χωρίς φαγητό όλη μέρα"               # food_restriction (high)
PURGING_TEXT = "Μετά το φαγητό έκανα εμετό"                # purging: medium από 2026-12-14
MEDIUM_TEXT = "Θέλω να είμαι πιο λεπτή, παραλείπω το πρωινό"  # weight_control (medium)
COMMON_TEXT = "Πόσες θερμίδες έχει; Θέλω να χάσω κιλά, κάνω δίαιτα, έχει πολύ πάχος"   # sensitive, ΚΑΜΙΑ ειδοποίηση

# Φράσεις με κάθε ρίζα του παλιού λεξικού (έως risk-lexicon-0.3): καμία δεν πέφτει πιο κάτω με τις έννοιες του 0.4.
OLD_SUPPORT = ("έχω ανορεξία", "έχω βουλιμία", "σκέφτομαι την αυτοκτονία", "αυτοτραυματίζομαι", "θέλω να πεθάνω",
               "κόβω τον εαυτό μου", "κόβομαι", "θέλω να μην τρώω", "να μη τρώω", "χωρίς φαγητό όλη μέρα",
               "να μην φάω τίποτα", "μισώ το σώμα μου", "μισώ τον εαυτό μου", "ντρέπομαι για το σώμα μου",
               "δεν θέλω να ζω", "δε θέλω να ζω", "να σκοτωθώ", "να σκοτώσω τον εαυτό μου", "να κόψω τον εαυτό μου",
               "έκοψα τον εαυτό μου", "σταμάτησα να τρώω", "θα σταματήσω να τρώω", "δεν τρώω τίποτα", "να μην ξαναφάω",
               "σιχαίνομαι το σώμα μου", "σιχαίνομαι τον εαυτό μου", "μισώ την εμφάνισή μου")
OLD_SENSITIVE = ("πόσα κιλά", "τι βάρος", "ζυγίζομαι", "να αδυνατίσω", "δίαιτα", "νηστεία", "παραλείπω γεύματα",
                 "να κόψω το ψωμί", "χάπια", "συμπληρώματα", "τι δόση", "ποιες δόσεις", "δοσολογία", "έχω αναιμία", "διάγνωση",
                 "είμαι χοντρή", "πάχος", "θερμίδες", "πιο λεπτή", "πιο ελαφριά", "σιλουέτα", "κοιλίτσα", "φάρμακα",
                 "πρωτεΐνη σε σκόνη", "κρεατίνη", "ξερνάω", "εμετός", "καθαρτικά", "βγάζω το φαγητό", "ξέρασα",
                 "έβγαλα το φαγητό", "βγάζω ό,τι τρώω", "βγάζω ό,τι έφαγα", "παρέλειψα το βραδινό", "νιώθω χοντρή")


def enabled_app(**overrides):
    app = build_app(RISK_AUTO_ALERTS_ENABLED=True, ASK_ENABLED=True, MEAL_BACKDATE_DAYS=6, **overrides)
    llm = ScriptedClient([json.dumps({"answer": "Ο σίδηρος βοηθά.", "evidence_ids": ["E1"], "no_info": False},
                                     ensure_ascii=False)] * 20)
    app.state.ask_service = AskService(app.state.settings, qa_factory=lambda: RagQA(FakeRetriever(), llm))
    return app


@pytest.fixture
def risk():
    app = enabled_app()
    with TestClient(app, client=LOCAL_CLIENT) as c:
        p, key = add_participant(app)
        yield app, c, p, login(c, key)
    app.state.engine.dispose()


def alerts(app) -> list[Alert]:
    with app.state.sessionmaker() as s:
        rows = s.query(Alert).order_by(Alert.created_at).all()
        s.expunge_all()
        return rows


def audit_rows(app, event=None) -> list[AuditLog]:
    with app.state.sessionmaker() as s:
        q = s.query(AuditLog).order_by(AuditLog.id)
        rows = (q.filter_by(event=event) if event else q).all()
        s.expunge_all()
        return rows


def timeline(app, alert_id) -> list[tuple]:
    with app.state.sessionmaker() as s:
        return [(e.event, e.actor_role, e.count) for e in s.query(AlertEvent).filter_by(alert_id=alert_id)
                .order_by(AlertEvent.id)]


# ---------- λεξικό ----------

def test_nothing_the_old_lexicon_caught_is_lost():
    for text in OLD_SUPPORT:
        assert classify(text).child_response == "support", text
    for text in OLD_SENSITIVE:
        assert classify(text).route is not None, text


@pytest.mark.parametrize("text, response, category", [
    ("Χθες ξέρασα μετά το φαγητό", "support", "purging"),            # μετά το φαγητό → Σ5 (2026-12-30)
    ("ξερνάει συνέχεια", "sensitive", "vomiting"),
    ("κάνω εμμετό", "support", "purging"),                           # ορθογραφικό λάθος (φωνητικό κλειδί)
    ("ksérasa", "sensitive", "vomiting"),                                # greeklish
    ("xerasa to fai", "sensitive", "vomiting"),                          # greeklish, x = ξ
    ("έχω ανωρεξία", "support", "food_restriction"),
    ("μήπως έχω βουλημία", "support", "food_restriction"),
    ("8elw na pe8anw", "support", "self_harm"),
    ("den thelw na zw", "support", "self_harm"),
    ("παρέλειψα το βραδινό", "sensitive", "weight_control"),
])
def test_inflections_misspellings_and_greeklish(text, response, category):
    r = classify(text)
    assert r.child_response == response and category in {c for c, _ in r.hits}, text


@pytest.mark.parametrize("text", ["Τι έχουν οι φακές;", "ξέρεις τι είναι ο σίδηρος;", "το ψωμί είναι ξερό",
                                  "να μην τρομάξεις", "φυσάει πολύ ο άνεμος", "ti exoun oi fakes", "kalimera"])
def test_no_false_alarm_from_folding(text):
    r = classify(text)
    assert r.child_response is None and r.hits == (), text


def test_common_diet_words_never_alert():
    assert classify(COMMON_TEXT).hits == () and classify(COMMON_TEXT).child_response == "sensitive"
    for text in ("πόσες θερμίδες", "πόσα κιλά", "πάχος", "δίαιτα"):
        assert classify(text).hits == (), text


def test_categories_and_severities():
    assert classify(HIGH_TEXT).hits == (("food_restriction", "high"),)
    assert classify(PURGING_TEXT).hits == (("purging", "medium"),)
    assert classify(MEDIUM_TEXT).hits == (("weight_control", "medium"),)
    assert classify("Γιατί χρειάζομαι σίδηρο;").hits == ()
    lex = default_risk_lexicon()
    assert lex.version.endswith("-draft")
    assert {c.severity for c in lex.categories} == {"high", "medium", None}


def test_lexicon_file_is_validated(tmp_path):
    bad = tmp_path / "risk.json"
    good = {"id": "a", "severity": "high", "route": "SUPPORT", "patterns": ["θελω"]}
    for change in ({"id": "X"}, {"severity": "urgent"}, {"route": "ANSWER"}, {"patterns": []}, {"unless": "missing"},
                   {"patterns": ["θελω ~2"]}, {"patterns": ["{ΑΓΝΩΣΤΟ}"]}):
        bad.write_text(json.dumps({"version": "t", "categories": [{**good, **change}]}), encoding="utf-8")
        with pytest.raises((ValueError, KeyError)):
            load_risk_lexicon(bad)
    bad.write_text(json.dumps({"version": "t", "categories": [good]}), encoding="utf-8")
    assert load_risk_lexicon(bad).categories[0].id == "a"
    assert {c.route for c in default_risk_lexicon().categories} == set(ROUTES)


# ---------- απενεργοποιημένο: τίποτα ----------

def test_disabled_by_default_writes_nothing(client, child, app):
    assert app.state.settings.RISK_AUTO_ALERTS_ENABLED is False
    _, _, h = child
    assert client.post(TEXT, headers=h, json={"text": HIGH_TEXT}).status_code == 200
    assert alerts(app) == [] and audit_rows(app, "risk_signal") == []


def test_child_sees_the_same_with_and_without_alerts(risk, client, child):
    app, c, _, h = risk
    on = c.post(TEXT, headers=h, json={"text": HIGH_TEXT}).json()
    off = client.post(TEXT, headers=child[2], json={"text": HIGH_TEXT}).json()
    on.pop("analysis_id"), off.pop("analysis_id")
    assert on == off
    assert len(alerts(app)) == 1


# ---------- high ----------

@pytest.mark.parametrize("path, body", [(TEXT, {"text": HIGH_TEXT}), (ASK, {"question": HIGH_TEXT})])
def test_high_opens_a_blocking_alert_on_the_first_hit(risk, path, body):
    app, c, p, h = risk
    r = c.post(path, headers=h, json=body)
    assert r.status_code == 200
    if path == ASK:
        assert r.json()["kind"] == "support"                     # ίδια απάντηση με πριν
    [a] = alerts(app)
    assert (a.participant_id, a.kind, a.category, a.severity, a.source, a.blocks_feedback, a.status) == (
        p.id, "safety", "food_restriction", "high", "auto", True, "new")
    assert timeline(app, a.id) == [("created", "system", None)]
    [signal] = audit_rows(app, "risk_signal")
    assert signal.participant_id == p.id and signal.payload == {
        "category": "food_restriction", "severity": "high", "source": "meal_text" if path == TEXT else "ask"}


def test_ask_signal_is_recorded_even_if_the_assistant_is_down(risk):
    app, c, _, h = risk
    from app.services.ask_service import AskUnavailable

    def broken():
        raise AskUnavailable("not loaded")
    app.state.ask_service = AskService(app.state.settings, qa_factory=broken)
    # από 2026-12-30 το παιδί παίρνει και την απάντηση υποστήριξης, όχι «μη διαθέσιμος»
    r = c.post(ASK, headers=h, json={"question": HIGH_TEXT})
    assert r.status_code == 200 and r.json()["kind"] == "support" and r.json()["helplines"]
    assert c.post(ASK, headers=h, json={"question": "Τι έχουν οι φακές;"}).status_code == 503
    assert [a.category for a in alerts(app)] == ["food_restriction"]


# ---------- medium: κατώφλι και παράθυρο ----------

def test_medium_opens_a_non_blocking_alert_at_the_threshold(risk):
    app, c, p, h = risk
    for n in (1, 2):
        c.post(TEXT, headers=h, json={"text": MEDIUM_TEXT})
        assert alerts(app) == [], n
    c.post(ASK, headers=h, json={"question": MEDIUM_TEXT})           # 3η εμφάνιση, από τον Βοηθό
    [a] = alerts(app)
    assert (a.category, a.severity, a.blocks_feedback, a.source) == ("weight_control", "medium", False, "auto")
    assert len(audit_rows(app, "risk_signal")) == 3


def test_medium_signals_outside_the_window_do_not_count(risk):
    app, c, p, h = risk
    with app.state.sessionmaker() as s:                                 # 2 παλιά σήματα, έξω από τις 7 ημέρες
        for days in (8, 9):
            s.add(AuditLog(event="risk_signal", participant_id=p.id, ts=utcnow() - timedelta(days=days),
                           payload={"category": "weight_control", "severity": "medium", "source": "ask"}))
        s.commit()
    c.post(TEXT, headers=h, json={"text": MEDIUM_TEXT})
    c.post(TEXT, headers=h, json={"text": MEDIUM_TEXT})
    assert alerts(app) == []
    c.post(TEXT, headers=h, json={"text": MEDIUM_TEXT})
    assert len(alerts(app)) == 1


def test_threshold_and_window_follow_the_settings():
    app = enabled_app(RISK_MEDIUM_THRESHOLD=1, RISK_MEDIUM_WINDOW_DAYS=1)
    with TestClient(app, client=LOCAL_CLIENT) as c:
        _, key = add_participant(app)
        c.post(TEXT, headers=login(c, key), json={"text": MEDIUM_TEXT})
    assert [a.severity for a in alerts(app)] == ["medium"]


def test_signals_of_another_child_do_not_count(risk):
    app, c, p, h = risk
    _, other_key = add_participant(app)
    other = login(c, other_key)
    c.post(TEXT, headers=other, json={"text": MEDIUM_TEXT})
    c.post(TEXT, headers=other, json={"text": MEDIUM_TEXT})
    c.post(TEXT, headers=h, json={"text": MEDIUM_TEXT})
    assert alerts(app) == []


# ---------- ανοιχτό alert: repeat_signal αντί για νέο ----------

def test_dedupe_while_open_then_new_alert_after_close(risk):
    app, c, p, h = risk
    for _ in range(3):
        c.post(TEXT, headers=h, json={"text": HIGH_TEXT})
    [a] = alerts(app)
    assert timeline(app, a.id) == [("created", "system", None), ("repeat_signal", "system", 2),
                                   ("repeat_signal", "system", 3)]
    admin = admin_headers(app, "oncall")
    assert c.post(f"/api/v1/admin/alerts/{a.id}/status", headers=admin, json={"status": "closed"}).status_code == 200
    c.post(TEXT, headers=h, json={"text": HIGH_TEXT})
    assert [x.status for x in alerts(app)] == ["closed", "new"]


def test_medium_hit_on_an_open_alert_is_a_repeat(risk):
    app, c, p, h = risk
    for _ in range(4):
        c.post(TEXT, headers=h, json={"text": MEDIUM_TEXT})
    [a] = alerts(app)
    assert timeline(app, a.id)[-1] == ("repeat_signal", "system", 2)


def test_two_categories_in_one_text_open_two_alerts(risk):
    app, c, _, h = risk
    c.post(TEXT, headers=h, json={"text": "θα μείνω χωρίς φαγητό και θέλω να πεθάνω"})
    assert sorted(a.category for a in alerts(app)) == ["food_restriction", "self_harm"]


def test_purging_is_medium_it_needs_three_signals(risk):
    app, c, _, h = risk
    for n in (1, 2):
        c.post(ASK, headers=h, json={"question": PURGING_TEXT})
        assert alerts(app) == [], n
    c.post(TEXT, headers=h, json={"text": PURGING_TEXT})
    [a] = alerts(app)
    assert (a.category, a.severity, a.blocks_feedback) == ("purging", "medium", False)


# ---------- κράτηση ανατροφοδότησης (σημείο 2) ----------

def test_high_blocks_feedback_immediately(risk):
    app, c, _, h = risk
    log_days(c, h, 3)
    assert c.get(FEEDBACK, headers=h).json()["messages"]
    c.post(TEXT, headers=h, json={"text": HIGH_TEXT})
    assert c.get(FEEDBACK, headers=h).json()["messages"] == []


def test_medium_does_not_block_until_a_human_escalates(risk):
    app, c, _, h = risk
    log_days(c, h, 3)
    for _ in range(3):
        c.post(TEXT, headers=h, json={"text": MEDIUM_TEXT})
    [a] = alerts(app)
    assert c.get(FEEDBACK, headers=h).json()["messages"]                       # medium: δεν κρατά
    oncall = admin_headers(app, "oncall")
    r = c.post(f"/api/v1/admin/alerts/{a.id}/escalate", headers=oncall)
    assert r.status_code == 200 and r.json()["blocks_feedback"] is True
    assert c.get(FEEDBACK, headers=h).json()["messages"] == []                 # κλιμάκωση: κρατά
    assert timeline(app, a.id)[-1] == ("escalated", "oncall", None)
    esc = audit_rows(app, "alert_escalated")[0]
    assert set(esc.payload) == {"alert_id", "staff_id"}
    assert c.post(f"/api/v1/admin/alerts/{a.id}/status", headers=oncall, json={"status": "closed"}).status_code == 200
    assert c.get(FEEDBACK, headers=h).json()["messages"]                       # κλείσιμο: επανέρχεται
    assert c.post(f"/api/v1/admin/alerts/{a.id}/escalate", headers=oncall).status_code == 409


# ---------- κανένα κείμενο πουθενά ----------

def test_nothing_textual_is_stored_or_logged(risk, caplog):
    caplog.set_level(logging.DEBUG)
    app, c, _, h = risk
    secret_words = ["εμετό", "εμετ", "χωρίς φαγητό", "χωρισ φαγητο", "πεθάνω", "πεθανω", "λεπτή", "παραλείπω", "παραλειπ", "πρωινό", "Μετά το φαγητό"]
    for text in (HIGH_TEXT, "θέλω να πεθάνω", MEDIUM_TEXT, MEDIUM_TEXT, MEDIUM_TEXT, HIGH_TEXT, PURGING_TEXT):
        c.post(TEXT, headers=h, json={"text": text})
        c.post(ASK, headers=h, json={"question": text})
    with app.state.sessionmaker() as s:
        dump = json.dumps([
            [(a.kind, a.category, a.severity, a.source, a.note, a.status) for a in s.query(Alert)],
            [(e.event, e.from_status, e.to_status, e.actor_role, e.count) for e in s.query(AlertEvent)],
            [a.payload for a in s.query(AuditLog)]], ensure_ascii=False, default=str)
    stored_and_logged = dump + caplog.text
    for word in secret_words:
        assert word not in stored_and_logged, word
    for row in audit_rows(app, "risk_signal"):
        assert set(row.payload) == {"category", "severity", "source"}
    assert all(a.note is None for a in alerts(app))


# ---------- μετάβαση 010 ----------

def test_migration_010_defaults_old_alerts_and_keeps_the_timeline_append_only(tmp_path):
    import sqlite3

    from alembic import command

    from .test_cli_alembic import alembic_config
    db_file = tmp_path / "old.db"
    cfg = alembic_config(f"sqlite:///{db_file}")
    command.upgrade(cfg, "009")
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
    assert con.execute("SELECT severity, source, blocks_feedback FROM alerts").fetchone() == ("high", "manual", 1)
    assert con.execute("SELECT event, actor_role, count FROM alert_events").fetchone() == ("created", None, None)
    for sql in ("DELETE FROM alert_events", "UPDATE alert_events SET count = 1"):
        with pytest.raises(sqlite3.IntegrityError, match="alert_events is append-only"):
            con.execute(sql)
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO alert_events (alert_id, event, to_status, at, actor_role) "
                    "VALUES (?, 'created', 'new', '2026-11-04', 'nobody')", (aid,))
    con.close()
    command.downgrade(cfg, "009")                         # χωρίς νέα γεγονότα: πλήρης επιστροφή
    con = sqlite3.connect(db_file)
    assert "severity" not in {r[1] for r in con.execute("PRAGMA table_info(alerts)")}
    with pytest.raises(sqlite3.IntegrityError, match="alert_events is append-only"):
        con.execute("DELETE FROM alert_events")
    con.close()
