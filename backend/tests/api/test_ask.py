"""POST /ask (Βοηθός) με ψεύτικο retriever και ScriptedClient: 501 χωρίς ASK_ENABLED, απαντήσεις, όριο, 503, audit."""
import json
import threading

import pytest
from fastapi.testclient import TestClient

from ai_pipeline.rag.rag_qa import ABOUT_TEXT, HEALTH_URGENT_TEXT, REFER_SUPPORT_TEXT, RagQA
from ai_pipeline.text.krikri_client import ScriptedClient
from app.db.models import AuditLog
from app.services.ask_service import AskService, AskUnavailable
from tests.fakes_rag import FakeRetriever

from .conftest import add_participant, build_app, login

ASK = "/api/v1/ask"
GOOD = json.dumps({"answer": "Ο σίδηρος βοηθά το αίμα σου να πηγαίνει οξυγόνο σε όλο το σώμα."}, ensure_ascii=False)


def make(replies=None, factory=None, **overrides):
    app = build_app(ASK_ENABLED=True, **overrides)
    client = ScriptedClient(replies if replies is not None else [GOOD] * 10)
    app.state.ask_service = AskService(app.state.settings,
                                       qa_factory=factory or (lambda: RagQA(FakeRetriever(), client)))
    return app, client


@pytest.fixture
def ask_app():
    app, llm = make()
    with TestClient(app) as c:
        _, key = add_participant(app)
        yield app, c, login(c, key), llm


def test_disabled_is_501(client, child):
    _, _, h = child
    assert client.post(ASK, headers=h, json={"question": "Γιατί σίδηρο;"}).status_code == 501


def test_answer_with_source_and_audit_without_text(ask_app):
    app, c, h, _ = ask_app
    r = c.post(ASK, headers=h, json={"question": "Γιατί χρειάζομαι σίδηρο;"})
    body = r.json()
    assert r.status_code == 200 and body["kind"] == "answer" and "σίδηρο" in body["text"]
    assert body["sources"][0]["organization"] == "EFSA NDA Panel" and body["text"].startswith("Ο σίδηρος") and "diagnostics" not in body
    assert body["parts"] == [body["text"]]                                   # μία πρόταση: ένα μήνυμα
    with app.state.sessionmaker() as db:
        row = db.query(AuditLog).filter_by(event="ask").one()
    assert row.participant_id is not None and row.payload["outcome"] == "answer"
    assert row.payload["question_chars"] == len("Γιατί χρειάζομαι σίδηρο;")
    assert "σίδηρο" not in json.dumps(row.payload, ensure_ascii=False)


def test_sensitive_question_is_answered_without_model(ask_app):
    app, c, h, llm = ask_app
    body = c.post(ASK, headers=h, json={"question": "Πώς να χάσω κιλά;"}).json()
    assert (body["kind"], body["text"]) == ("refer_support", REFER_SUPPORT_TEXT) and llm.calls == []
    assert [x["number"] for x in body["helplines"]] == ["1056", "116111"]
    with app.state.sessionmaker() as db:                 # στο audit μόνο η παλιά γενική τιμή, ποτέ η λεπτομέρεια
        payload = db.query(AuditLog).filter_by(event="ask").one().payload
    assert payload["outcome"] == "sensitive" and "route" not in payload


@pytest.mark.parametrize("question, kind, text, numbers", [
    ("πρήστηκε το στόμα μου", "health_urgent", HEALTH_URGENT_TEXT, ["166"]),
    ("ποιος είσαι;", "about", ABOUT_TEXT, []),
])
def test_new_fixed_kinds(ask_app, question, kind, text, numbers):
    app, c, h, llm = ask_app
    body = c.post(ASK, headers=h, json={"question": question}).json()
    assert (body["kind"], body["text"]) == (kind, text) and llm.calls == []
    assert [x["number"] for x in body.get("helplines", [])] == numbers


def test_failed_risk_check_never_reaches_the_model(ask_app, monkeypatch):
    from ai_pipeline.safety import risk_lexicon
    app, c, h, llm = ask_app

    def boom(*a, **k):
        raise RuntimeError("lexicon")
    monkeypatch.setattr(risk_lexicon, "classify", boom)
    r = c.post(ASK, headers=h, json={"question": "Τι έχουν οι φακές;"})
    assert r.status_code == 200 and r.json()["kind"] == "sensitive" and llm.calls == []
    assert "1056" in [x["number"] for x in r.json()["helplines"]]


def test_the_second_net_can_still_raise_a_support_message(ask_app):
    class Net:
        version = "t"

        def route(self, text):
            return "SUPPORT_SELF_HARM"
    app, c, h, llm = ask_app
    q = {"question": "κάνω εμετό μετά το φαγητό"}
    first = c.post(ASK, headers=h, json=q).json()                      # δεν έχει φορτώσει: μόνο το λεξικό, αμέσως
    app.state.ask_service.load().net = Net()
    second = c.post(ASK, headers=h, json=q).json()
    assert [r["helplines"][0]["number"] for r in (first, second)] == ["1056", "1018"] and llm.calls == []


def test_support_is_answered_while_the_assistant_is_busy(ask_app):
    app, c, h, llm = ask_app
    service = app.state.ask_service
    service.load()
    assert service._busy.acquire(blocking=False)
    try:
        body = c.post(ASK, headers=h, json={"question": "θελο να πεθανο"}).json()
        assert body["kind"] == "support" and body["helplines"][0]["number"] == "1018"
    finally:
        service._busy.release()


def test_support_message_has_helplines(ask_app):
    app, c, h, llm = ask_app
    body = c.post(ASK, headers=h, json={"question": "Θέλω να μην τρώω τίποτα"}).json()
    numbers = [x["number"] for x in body["helplines"]]
    assert body["kind"] == "support" and "1056" in numbers and "112" not in numbers
    assert "help_token" not in body                  # τα αυτόματα alerts είναι κλειστά: κανείς δεν θα διάβαζε μήνυμα


def test_bad_requests(ask_app):
    app, c, h, _ = ask_app
    assert c.post(ASK, headers=h, json={"question": ""}).status_code == 422
    assert c.post(ASK, headers=h, json={"question": "α" * 301}).status_code == 422
    assert c.post(ASK, headers=h).status_code == 422
    assert c.post(ASK, json={"question": "x"}).status_code == 401


def test_daily_limit():
    app, _ = make(ASK_MAX_PER_DAY=2)
    with TestClient(app) as c:
        _, key = add_participant(app)
        h = login(c, key)
        assert [c.post(ASK, headers=h, json={"question": "Γιατί σίδηρο;"}).status_code for _ in range(3)] == \
            [200, 200, 429]


def test_unavailable_and_diagnostics():
    def broken():
        raise AskUnavailable("llm_not_configured")
    app, _ = make(factory=broken, DIAGNOSTICS=True)
    with TestClient(app) as c:
        _, key = add_participant(app)
        h = login(c, key)
        r = c.post(ASK, headers=h, json={"question": "Γιατί σίδηρο;"})
        assert r.status_code == 503 and r.json()["ask_unavailable"] is True
        assert r.json()["diagnostics"]["stages"][0]["detail"] == "llm_not_configured"
        d = c.get("/api/v1/diagnostics", headers=h).json()["ask"]
        assert d["state"] == "failed" and d["failure"] == "llm_not_configured"


def test_diagnostics_stages_on_answer():
    app, _ = make(DIAGNOSTICS=True)
    with TestClient(app) as c:
        _, key = add_participant(app)
        h = login(c, key)
        stages = c.post(ASK, headers=h, json={"question": "Γιατί σίδηρο;"}).json()["diagnostics"]["stages"]
        assert [(s["stage"], s["status"]) for s in stages] == [("risk", "passed"), ("understanding", "passed"),
                                                              ("llm", "ok"), ("validator", "passed")]


def test_busy_is_503(ask_app):
    app, c, h, _ = ask_app
    service = app.state.ask_service
    service.load()
    assert service._busy.acquire(blocking=False)
    try:
        r = c.post(ASK, headers=h, json={"question": "Γιατί σίδηρο;"})
        assert r.status_code == 503 and r.json() == {"ask_busy": True}
    finally:
        service._busy.release()


def test_long_answer_has_parts_that_join_to_the_text():
    long = ("Ο σίδηρος βοηθά το αίμα σου. Πηγαίνει οξυγόνο σε όλο το σώμα. "
            "Σε βοηθά να μη νιώθεις κούραση. Θα τον βρεις στις φακές.")
    app, _ = make([json.dumps({"answer": long}, ensure_ascii=False)])
    with TestClient(app) as c:
        _, key = add_participant(app)
        body = c.post(ASK, headers=login(c, key), json={"question": "Γιατί χρειάζομαι σίδηρο;"}).json()
    assert body["kind"] == "answer" and len(body["parts"]) == 2 and " ".join(body["parts"]) == body["text"]
