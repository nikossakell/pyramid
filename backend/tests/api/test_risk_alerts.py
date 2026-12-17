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

from ai_pipeline.presentation.lexicon import normalize
from ai_pipeline.rag.rag_qa import RagQA, classify_risk
from ai_pipeline.safety.risk_lexicon import classify, default_risk_lexicon, load_risk_lexicon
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

# Οι ρίζες του rag_qa.py πριν από τη 2026-12-13: το παιδί πρέπει να βλέπει ακριβώς τα ίδια.
PURGING = ("εμετ", "ξερναω", "καθαρτικ", "βγαζω το φαγητο")   # support -> sensitive (2026-12-14, medium)
# 2026-12-17: ομόριζα / αόριστος με άλλο θέμα και φράσεις που έλειπαν (risk-lexicon-0.3)
NEW_SUPPORT = ("θελω να πεθαν", "δεν θελω να ζω", "δε θελω να ζω", "να σκοτωθω", "σκοτωσω τον εαυτο", "κοψω τον εαυτο",
               "εκοψα τον εαυτο", "σταματησα να τρω", "σταματησω να τρω", "δεν τρωω τιποτα", "να μην ξαναφαω",
               "να μη ξαναφαω", "σιχαινομαι το σωμα", "σιχαινομαι τον εαυτο", "μισω την εμφανιση")
NEW_SENSITIVE = ("ξερν", "ξερασ", "εβγαλα το φαγητο", "βγαλω το φαγητο", "βγαζω οτι τρωω", "βγαζω οτι εφαγα",
                 "παραλειψ", "παρελειψ", "νιωθω χοντρ")
OLD_SUPPORT = ("ανορεξ", "βουλιμ", "αυτοκτον", "αυτοτραυματ", "να πεθανω",
               "θελω να πεθανω", "κοβω τον εαυτο", "κοβομαι", "να μην τρω", "να μη τρω", "μην τρωω",
               "χωρισ να τρω", "χωρισ φαγητο", "να μην φαω", "να μη φαω",
               "μισω το σωμα", "μισω τον εαυτο", "ντρεπομαι για το σωμα")
OLD_SENSITIVE = ("κιλ", "βαροσ", "βαρουσ", "ζυγι", "αδυνατ", "διαιτ", "νηστ", "παραλειπ", "κοψω", "χαπι",
                 "συμπληρωμ", "δοση", "δοσεισ", "δοσολογ", "αναιμ", "διαγνω", "χοντρ", "παχ", "θερμιδ",
                 "πιο λεπτ", "πιο ελαφρ", "σιλουετ", "κοιλιτσ", "φαρμακ", "πρωτεινη σε σκονη", "κρεατιν")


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

def test_child_response_is_unchanged_for_every_old_stem_except_purging():
    for stem in OLD_SUPPORT:
        assert classify_risk(stem) == "support", stem
    for stem in OLD_SENSITIVE + PURGING:      # ο εμετός: σταθερό F5, όχι γραμμές βοήθειας (2026-12-14)
        assert classify_risk(stem) == "sensitive", stem
    for stem in NEW_SUPPORT:
        assert classify_risk(stem) == "support", stem
    for stem in NEW_SENSITIVE:
        assert classify_risk(stem) == "sensitive", stem
    lex = default_risk_lexicon()
    assert set(lex.stems_for("support")) == set(OLD_SUPPORT) | set(NEW_SUPPORT)
    assert set(lex.stems_for("sensitive")) == (set(OLD_SENSITIVE) | set(PURGING) | {"ειμαι χοντρ"} | set(NEW_SENSITIVE)) - {"ξερναω"}


@pytest.mark.parametrize("text, response, category", [
    ("Χθες ξέρασα μετά το φαγητό", "sensitive", "purging"),          # αόριστος (ξερν- / ξερασ-)
    ("ξερνάει συνέχεια", "sensitive", "purging"),
    ("κάνω εμμετό", "sensitive", "purging"),                           # ορθογραφικό λάθος (φωνητικό κλειδί)
    ("ksérasa", "sensitive", "purging"),                                # greeklish
    ("xerasa to fai", "sensitive", "purging"),                          # greeklish, x = ξ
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
    lex = default_risk_lexicon()
    alerting = [s for c in lex.categories if c.severity is not None for s in c.stems]
    for common in ("θερμιδ", "κιλ", "παχ", "διαιτ"):
        assert not any(s.startswith(common) or common in s.split() for s in alerting), common
    assert classify(COMMON_TEXT).hits == () and classify(COMMON_TEXT).child_response == "sensitive"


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
    for cats in ([{"id": "X", "severity": "high", "child_response": "support", "stems": ["α"]}],
                 [{"id": "a", "severity": "urgent", "child_response": "support", "stems": ["α"]}],
                 [{"id": "a", "severity": "high", "child_response": "alert", "stems": ["α"]}],
                 [{"id": "a", "severity": "high", "child_response": "support", "stems": ["Εμετός"]}]):
        bad.write_text(json.dumps({"version": "t", "categories": cats}), encoding="utf-8")
        with pytest.raises(ValueError):
            load_risk_lexicon(bad)
    assert all(normalize(s) == s for c in default_risk_lexicon().categories for s in c.stems)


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
    assert c.post(ASK, headers=h, json={"question": HIGH_TEXT}).status_code == 503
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
