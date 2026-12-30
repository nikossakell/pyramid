"""Αποτυχίες του LLM (βήμα K2): το παιδί βλέπει πάντα σταθερό κείμενο, ποτέ 500. Πραγματικός client πάνω από τοπικό
ψεύτικο server σε επίπεδο socket (τα bytes της απάντησης ορίζονται ακριβώς). Κανένα πραγματικό μοντέλο.
Από το K3 η κλήση γίνεται στο παρασκήνιο: κάθε test ελέγχει το GET πριν ΚΑΙ μετά την παραγωγή."""
import contextlib
import http.client
import json
import socket
import threading
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from ai_pipeline.presentation import prompts
from ai_pipeline.text.krikri_client import LLMError, OpenAICompatibleClient
from app.db.models import AuditLog, FeedbackRecord
from app.services.system_status import http_llm_probe

from .conftest import LOCAL_CLIENT, add_participant, admin_headers, assert_no_numbers, build_app, login
from .test_feedback import FEEDBACK, log_days, wait_idle

MODEL = "pyramid-krikri"
MESSAGES = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
GOOD = "Δοκίμασε πιο συχνά τροφές με ασβέστιο, όπως γαλακτοκομικά."
OK = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
SLACK_S = 1.0      # περιθώριο για αργό μηχάνημα· οι ψεύτικοι servers θα συνέχιζαν πολύ περισσότερο


def ok(body: bytes) -> bytes:
    return OK + b"Content-Length: %d\r\n\r\n" % len(body) + body


def completion(text=GOOD, **choice) -> bytes:
    return ok(json.dumps({"model": MODEL, "choices": [{"message": {"content": text}, **choice}]}).encode())


class RawServer:
    """reply: τα bytes της απάντησης, ή συνάρτηση (σύνδεση) για αργές απαντήσεις."""

    def __init__(self, reply):
        self.reply, self.requests = reply, []
        self.client_gone = threading.Event()          # ο client έκλεισε τη σύνδεση πριν τελειώσει η απάντηση
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.url = f"http://127.0.0.1:{self.listener.getsockname()[1]}/v1"
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                conn, _ = self.listener.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn):
        with conn, conn.makefile("rb") as f:
            head = b"".join(iter(f.readline, b"\r\n")) if f.peek(1) else b""
            if not head:
                return                                # η σύνδεση έκλεισε χωρίς αίτημα
            length = next((int(h.split(b":")[1]) for h in head.split(b"\r\n")
                           if h.lower().startswith(b"content-length:")), 0)
            self.requests.append((head, f.read(length)))
            try:
                self.reply(conn) if callable(self.reply) else conn.sendall(self.reply)
            except OSError:
                self.client_gone.set()


@contextlib.contextmanager
def serve(reply):
    server = RawServer(reply)
    try:
        yield server
    finally:
        server.listener.close()


def drip(prefix: bytes, seconds: float = 10.0):
    """Ένα byte κάθε 50 ms: κάθε λειτουργία socket πετυχαίνει, άρα το timeout ανά socket δεν λήγει ποτέ."""
    def reply(conn):
        conn.sendall(prefix)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            conn.sendall(b"a")
            time.sleep(0.05)
    return reply


def llm_threads() -> list[threading.Thread]:
    return [t for t in threading.enumerate() if t.name == "llm-call"]


def wait_until(condition, seconds: float = 3.0) -> bool:
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        time.sleep(0.01)
    return condition()


@pytest.fixture
def feedback(tmp_path):
    """GET, αναμονή για την παραγωγή, δεύτερο GET· με τον client που φτιάχνει η ίδια η εφαρμογή. Βάση σε αρχείο: η
    παραγωγή στο παρασκήνιο έχει δική της σύνδεση, όπως στην πραγματική εφαρμογή."""
    def run(url, timeout_s=5.0):
        app = build_app(DATABASE_URL=f"sqlite:///{tmp_path / 'llm.sqlite'}", MEAL_BACKDATE_DAYS=6,
                        PRESENTER_MODE="live", LLM_BASE_URL=url, LLM_MODEL=MODEL, PRESENTER_TIMEOUT_SECONDS=timeout_s)
        _, key = add_participant(app)
        try:
            with TestClient(app, raise_server_exceptions=False) as client:  # εξαίρεση -> 500, όπως στον πραγματικό server
                headers = login(client, key)
                log_days(client, headers, 3)
                t0 = time.monotonic()
                first = client.get(FEEDBACK, headers=headers)
                get_s = time.monotonic() - t0
                wait_idle(app)
                total_s = time.monotonic() - t0
                second = client.get(FEEDBACK, headers=headers)
            with app.state.sessionmaker() as db:
                records = [p for rec in db.query(FeedbackRecord).order_by(FeedbackRecord.created_at)
                           for p in rec.presented]
                rows = db.query(AuditLog).order_by(AuditLog.id).all()
                generations = [a.payload for a in rows if a.event == "feedback_generation"]
                presented = [a.payload["shown"] for a in rows if a.event == "feedback_presented"]
        finally:
            app.state.engine.dispose()
        return SimpleNamespace(first=first, second=second, records=records, generations=generations,
                               presented=presented, get_s=get_s, total_s=total_s)
    return run


def assert_templates(f, outcome, expected_error=""):
    """Σταθερό κείμενο πριν και μετά την αποτυχία, και ο λόγος της στο audit."""
    for r in (f.first, f.second):
        assert r.status_code == 200, r.text
        assert_no_numbers(r.json())
        assert GOOD not in r.text
    texts = [m["text"] for m in f.first.json()["messages"]]
    assert texts and [m["text"] for m in f.second.json()["messages"]] == texts
    assert [p["shown_text"] for p in f.records] == texts and all("generated" not in p for p in f.records)
    assert [(g["outcome"], expected_error in g["llm_error"]) for g in f.generations] == [(outcome, True)] * len(texts)
    assert [[(s["source"], s["reason"]) for s in shown] for shown in f.presented] == [
        [("template", "pending")] * len(texts), [("template", outcome)] * len(texts)]


# ---------- 1. κάθε εξαίρεση -> LLMError -> σταθερό κείμενο ----------

SECRET_TEXT = b"SECRET-MODEL-TEXT"
BROKEN = {
    "IncompleteRead": (OK + b"Content-Length: 500\r\n\r\n{", "IncompleteRead"),
    "BadStatusLine": (SECRET_TEXT + b"\r\n\r\n", "BadStatusLine"),
    "UnicodeDecodeError": (ok(b"\xff\xfe"), "UnicodeDecodeError"),
    "HTTPException": (OK + b"X-Long: " + b"a" * 70_000 + b"\r\n\r\n", "LineTooLong"),       # άλλη HTTPException
    "OSError": (b"", "cannot reach"),                                                       # RemoteDisconnected
    "ValueError": (ok(b"1" * 5000), "ValueError"),                                          # όχι JSONDecodeError
    "JSONDecodeError": (ok(b"{"), "not JSON"),
    "RecursionError": (ok(b"[" * 200_000), "RecursionError"),                               # ούτε ValueError ούτε OSError
    "HTTPError": (b"HTTP/1.1 500 Error\r\nContent-Length: 0\r\n\r\n", "HTTP 500"),
}


@pytest.mark.parametrize("reply, expected_error", BROKEN.values(), ids=BROKEN.keys())
def test_every_llm_failure_gives_template_not_500(feedback, reply, expected_error):
    with serve(reply) as server:
        f = feedback(server.url)
        assert len(server.requests) == len(f.records) >= 1            # μία κλήση ανά μήνυμα: κάθε αποτυχία ελευθερώνει
    assert_templates(f, "error", expected_error)                      # τη θέση της ενεργής κλήσης
    assert SECRET_TEXT.decode() not in json.dumps([f.records, f.generations, f.presented])   # τίποτα από την απάντηση


@pytest.mark.parametrize("error", [http.client.HTTPException("x"), OSError("x"), ValueError("x")],
                         ids=lambda e: type(e).__name__)
def test_base_exception_classes_become_llm_error(monkeypatch, feedback, error):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(http.client.HTTPConnection, "getresponse", fail)
    with serve(completion(finish_reason="stop")) as server:
        with pytest.raises(LLMError):
            OpenAICompatibleClient(server.url, MODEL).generate(MESSAGES, 0.3, 10)
        f = feedback(server.url)
    assert_templates(f, "error")


@pytest.mark.parametrize("body", [b"[]", b"null", b'{"choices": null}', b'{"choices": [{"message": null}]}'])
def test_unexpected_shape_is_llm_error(body):
    with serve(ok(body)) as server, pytest.raises(LLMError, match="unexpected response shape"):
        OpenAICompatibleClient(server.url, MODEL).generate(MESSAGES, 0.3, 10)


# ---------- 2. finish_reason ----------

def test_complete_answer_is_shown(feedback):
    """Έλεγχος ότι τα παρακάτω αποτυγχάνουν για τον σωστό λόγο: με "stop" το ίδιο κείμενο εμφανίζεται."""
    with serve(completion(finish_reason="stop")) as server:
        f = feedback(server.url)
    assert GOOD not in f.first.text and GOOD in [m["text"] for m in f.second.json()["messages"]]
    assert "llm" in {p["source"] for p in f.records}


@pytest.mark.parametrize("choice", [{"finish_reason": "length"}, {"finish_reason": None}, {}],
                         ids=["length", "null", "missing"])
def test_answer_without_stop_is_rejected(feedback, choice):
    """Το κείμενο περνά τον validator· απορρίπτεται μόνο λόγω finish_reason."""
    with serve(completion(**choice)) as server:
        f = feedback(server.url)
    assert_templates(f, "error", "finish_reason")


# ---------- 3. κενό ή απόν system ----------

@pytest.mark.parametrize("messages", [
    [{"role": "system", "content": ""}, MESSAGES[1]], [{"role": "system", "content": "  \n\t "}, MESSAGES[1]],
    [{"role": "system", "content": None}, MESSAGES[1]], [{"role": "system"}, MESSAGES[1]],
    [*MESSAGES, {"role": "system", "content": " "}], [MESSAGES[1]], [],
], ids=["empty", "spaces", "null", "no content", "second is empty", "missing", "no messages"])
def test_empty_or_missing_system_is_value_error_before_any_request(messages):
    with serve(completion(finish_reason="stop")) as server:
        client = OpenAICompatibleClient(server.url, MODEL)
        with pytest.raises(ValueError, match="system message"):
            client.generate(messages, 0.3, 10)
        assert server.requests == []
        assert client.generate(MESSAGES, 0.3, 10).text == GOOD        # δεν έμεινε δεσμευμένη η θέση


def test_empty_system_in_the_app_gives_template_without_calling_the_llm(monkeypatch, feedback):
    monkeypatch.setattr(prompts, "SYSTEM_PROMPT", "  \n")
    with serve(completion(finish_reason="stop")) as server:
        f = feedback(server.url)
        assert server.requests == []
    assert_templates(f, "error", "ValueError")


# ---------- 4α. συνολικό όριο χρόνου ανά κλήση ----------

SLOW = {"silent": lambda conn: time.sleep(10),
        "slow headers": drip(OK + b"X-Slow: "),
        "slow body": drip(OK + b"Content-Length: 100000\r\n\r\n")}


@pytest.mark.parametrize("reply", SLOW.values(), ids=SLOW.keys())
def test_total_timeout_per_call(reply):
    with serve(reply) as server:
        t0 = time.monotonic()
        with pytest.raises(LLMError):
            OpenAICompatibleClient(server.url, MODEL, timeout_s=0.4).generate(MESSAGES, 0.3, 10)
        assert 0.3 <= time.monotonic() - t0 < 0.4 + SLACK_S


def test_total_timeout_closes_the_connection_and_ends_the_daemon_thread():
    """Ο server βλέπει ότι η σύνδεση έκλεισε, και το thread τελειώνει (ο server θα έστελνε bytes για 10 s)."""
    seen = []

    def reply(conn):
        seen.extend(llm_threads())
        SLOW["slow body"](conn)
    with serve(reply) as server:
        assert wait_until(lambda: not llm_threads())                  # κανένα υπόλοιπο από άλλο test
        with pytest.raises(LLMError, match="total timeout"):
            OpenAICompatibleClient(server.url, MODEL, timeout_s=0.4).generate(MESSAGES, 0.3, 10)
        assert server.client_gone.wait(2)
        assert len(seen) == 1 and seen[0].daemon
        seen[0].join(1)
        assert not seen[0].is_alive()


def slow_connect(monkeypatch, seconds):
    real_connect = http.client.HTTPConnection.connect

    def connect(self):
        time.sleep(seconds)                                           # δεν διακόπτεται, όπως ένα αργό DNS
        real_connect(self)
    monkeypatch.setattr(http.client.HTTPConnection, "connect", connect)


def test_late_connection_sends_nothing_and_keeps_the_slot_until_its_thread_ends(monkeypatch):
    """Αργό DNS / σύνδεση: το όριο ισχύει και εκεί και το prompt δεν στέλνεται μετά τη λήξη. Όσο ζει το thread, η θέση
    μένει δεσμευμένη, άρα ούτε εδώ συσσωρεύονται threads."""
    with serve(completion(finish_reason="stop")) as server:
        client = OpenAICompatibleClient(server.url, MODEL, timeout_s=0.2)
        assert wait_until(lambda: not llm_threads())
        with monkeypatch.context() as m:
            slow_connect(m, 1.5)
            t0 = time.monotonic()
            with pytest.raises(LLMError, match="total timeout"):
                client.generate(MESSAGES, 0.3, 10)
            for _ in range(5):
                with pytest.raises(LLMError, match="busy"):
                    client.generate(MESSAGES, 0.3, 10)
            assert time.monotonic() - t0 < 1.2                        # δεν περίμενε τη σύνδεση
            assert len(llm_threads()) == 1
            assert wait_until(lambda: not llm_threads())
        time.sleep(0.1)
        assert server.requests == []
        client.timeout_s = 5.0
        assert client.generate(MESSAGES, 0.3, 10).text == GOOD        # η θέση ελευθερώθηκε


@pytest.mark.parametrize("reply", SLOW.values(), ids=SLOW.keys())
def test_presenter_timeout_setting_is_the_total_limit(feedback, reply):
    with serve(reply) as server:
        f = feedback(server.url, timeout_s=0.4)
        assert len(server.requests) == len(f.records)                 # το 2ο μήνυμα δεν βρήκε «ενεργή» την κλήση που έληξε
    assert_templates(f, "timeout")                                    # και όταν λήξει πρώτο το όριο του socket
    assert f.total_s < len(f.records) * 0.4 + 2 * SLACK_S             # το όριο ισχύει για κάθε μήνυμα χωριστά


# ---------- 4β. έως μία ενεργή κλήση ----------

def test_feedback_requests_of_many_children_do_not_pile_up_llm_calls(tmp_path):
    """Αργό LLM και GET από 5 παιδιά: όλα απαντούν αμέσως, με μία ενεργή κλήση και ένα thread. Οι υπόλοιπες παραγωγές
    περιμένουν στην ουρά και γίνονται μία μία."""
    release, lock, active, most = threading.Event(), threading.Lock(), set(), []

    def reply(conn):
        with lock:
            active.add(conn)
            most.append(len(active))
        release.wait(20)
        with lock:
            active.discard(conn)
        conn.sendall(completion(finish_reason="stop"))

    with serve(reply) as server:
        app = build_app(DATABASE_URL=f"sqlite:///{tmp_path / 'k2.sqlite'}", MEAL_BACKDATE_DAYS=6,
                        PRESENTER_MODE="live", LLM_BASE_URL=server.url, LLM_MODEL=MODEL, PRESENTER_TIMEOUT_SECONDS=30)
        try:
            with TestClient(app, raise_server_exceptions=False) as client:
                children = []
                for _ in range(5):
                    p, key = add_participant(app)
                    headers = login(client, key)
                    log_days(client, headers, 3)
                    children.append((p.id, headers))

                for _, headers in children:
                    t0 = time.monotonic()
                    r = client.get(FEEDBACK, headers=headers)
                    assert time.monotonic() - t0 < SLACK_S            # δεν περιμένει το LLM (έως 20 s εδώ)
                    assert r.status_code == 200 and r.json()["messages"] and GOOD not in r.text
                assert wait_until(lambda: len(server.requests) == 1)
                time.sleep(0.2)
                assert len(server.requests) == len(llm_threads()) == 1
                release.set()
                wait_idle(app)
                for _, headers in children:
                    assert GOOD in [m["text"] for m in client.get(FEEDBACK, headers=headers).json()["messages"]]
                assert max(most) == 1                                 # ποτέ δύο κλήσεις μαζί
        finally:
            release.set()
            app.state.engine.dispose()


def test_slot_is_released_if_the_thread_cannot_start(monkeypatch):
    real_start = threading.Thread.start

    def start(self):
        if self.name == "llm-call":
            raise RuntimeError("can't start new thread")
        real_start(self)
    with serve(completion(finish_reason="stop")) as server:
        client = OpenAICompatibleClient(server.url, MODEL)
        with monkeypatch.context() as m:
            m.setattr(threading.Thread, "start", start)
            for _ in range(2):
                with pytest.raises(LLMError, match="RuntimeError"):   # και τη 2η φορά: όχι "busy"
                    client.generate(MESSAGES, 0.3, 10)
        assert client.generate(MESSAGES, 0.3, 10).text == GOOD


# ---------- 5. system-status: "ok" μόνο αν υπάρχει το LLM_MODEL ----------

def models(*ids) -> bytes:
    return ok(json.dumps({"object": "list", "data": [{"id": i} for i in ids]}).encode())


LISTED = {
    "exact": (MODEL, models("other:latest", MODEL), True),
    "ollama adds latest": (MODEL, models(f"{MODEL}:latest"), True),
    "explicit latest": (f"{MODEL}:latest", models(f"{MODEL}:latest"), True),
    "other tag listed": (MODEL, models(f"{MODEL}:v2"), False),
    "other tag wanted": (f"{MODEL}:v2", models(f"{MODEL}:latest"), False),
    "partial name": (MODEL, models(f"{MODEL}-old:latest", f"x/{MODEL}:latest"), False),
    "empty list": (MODEL, models(), False),
    "null data": (MODEL, ok(b'{"data": null}'), False),
    "not an object": (MODEL, ok(b"[]"), False),
    "200 without JSON": (MODEL, ok(b"OK"), False),
    "404": (MODEL, b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n", False),
    "IncompleteRead": (MODEL, OK + b"Content-Length: 500\r\n\r\n{", False),
}


@pytest.mark.parametrize("model, reply, found", LISTED.values(), ids=LISTED.keys())
def test_system_status_ok_only_if_the_model_is_listed(model, reply, found):
    with serve(reply) as server:
        app = build_app(LLM_BASE_URL=server.url, LLM_MODEL=model)
        with TestClient(app, client=LOCAL_CLIENT) as client:
            r = client.get("/api/v1/admin/system-status", headers=admin_headers(app, "oncall"))
        app.state.engine.dispose()
        assert server.requests[0][0].startswith(b"GET /v1/models ")
    assert r.status_code == 200 and r.json()["services"]["llm"] == ("ok" if found else "unavailable")
    assert "http://" not in r.text and "127.0.0.1" not in r.text      # κανένα URL στην έξοδο


def test_probe_has_a_total_timeout():
    with serve(SLOW["slow body"]) as server:
        t0 = time.monotonic()
        assert http_llm_probe(server.url, MODEL, 0.4) is False
        assert time.monotonic() - t0 < 0.4 + SLACK_S


# ---------- 6. .env.example ----------

def test_env_example_has_ollama_settings_commented_out():
    """Αντιγραφή του .env.example ΔΕΝ ενεργοποιεί το Krikri (K3, 7β)."""
    from .conftest import DATA
    text = (DATA.parent / ".env.example").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert "# LLM_BASE_URL=http://127.0.0.1:11434/v1" in lines and "# LLM_MODEL=pyramid-krikri" in lines
    assert not [x for x in lines if x.startswith(("LLM_BASE_URL=", "LLM_MODEL="))]
    assert "Docker" in text[text.index("# Ollama:"):text.index("# LLM_BASE_URL=")]
