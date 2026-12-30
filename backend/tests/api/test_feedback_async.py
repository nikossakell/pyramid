"""Βήμα K3: το GET /feedback/today δεν περιμένει ποτέ το LLM. Πραγματικός client πάνω από ψεύτικο, ελεγχόμενα αργό LLM
(τοπικό socket) και βάση SQLite σε αρχείο, ώστε αιτήματα και παραγωγή να έχουν χωριστές συνδέσεις. Κανένα μοντέλο."""
import json
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from ai_pipeline.presentation import krikri_presenter
from app.core.clock import utcnow
from app.db.models import Alert, AuditLog, FeedbackRecord, Participant
from app.services import feedback_service

from .conftest import add_participant, assert_no_numbers, build_app, login
from .test_feedback import FEEDBACK, log_days, wait_idle
from .test_llm_errors import MESSAGES, MODEL, RawServer, completion, llm_threads, wait_until

FAST_S = 1.0                # το ζητούμενο του K3· το ψεύτικο LLM αργεί έως 20 s
KRIKRI = {"σίδηρο": "Δοκίμασε πιο συχνά τροφές με σίδηρο, όπως όσπρια.",
          "ασβέστιο": "Δοκίμασε πιο συχνά τροφές με ασβέστιο, όπως γαλακτοκομικά."}


class FakeLLM(RawServer):
    """Απαντά ανάλογα με το θρεπτικό του prompt. gate κλειστό: δεν απαντά. fail=True: HTTP 500."""

    def __init__(self):
        self.gate, self.fail, self.texts = threading.Event(), False, dict(KRIKRI)
        self.gate.set()
        super().__init__(self._answer)

    def _answer(self, conn):
        user = json.loads(self.requests[-1][1])["messages"][1]["content"]
        fail, text = self.fail, next((t for n, t in self.texts.items() if f"συστατικό: {n}\n" in user), "άλλο")
        self.gate.wait(20)
        conn.sendall(b"HTTP/1.1 500 Error\r\nContent-Length: 0\r\n\r\n" if fail
                     else completion(text, finish_reason="stop"))


class Session:
    """Μία «διεργασία» της εφαρμογής και ένα παιδί με 3 πλήρεις ημέρες (μηνύματα για ασβέστιο και σίδηρο)."""

    def __init__(self, app, client, pid, headers):
        self.app, self.client, self.pid, self.headers = app, client, pid, headers

    def get(self):
        t0 = time.monotonic()
        r = self.client.get(FEEDBACK, headers=self.headers)
        assert time.monotonic() - t0 < FAST_S
        assert r.status_code == 200, r.text
        assert_no_numbers(r.json())
        return [m["text"] for m in r.json()["messages"]]

    def get_and_wait(self):
        texts = self.get()
        wait_idle(self.app)
        return texts

    def rows(self, event):
        with self.app.state.sessionmaker() as db:
            return [a.payload for a in db.query(AuditLog).filter_by(event=event, participant_id=self.pid)
                    .order_by(AuditLog.id)]

    def outcomes(self):
        return [p["outcome"] for p in self.rows("feedback_generation")]

    def last_shown(self):
        return [(s["source"], s["reason"]) for s in self.rows("feedback_presented")[-1]["shown"]]

    def records(self):
        with self.app.state.sessionmaker() as db:
            return [r.presented for r in db.query(FeedbackRecord).filter_by(participant_id=self.pid)
                    .order_by(FeedbackRecord.created_at)]

    def add_alert(self, kind="safety", **kwargs):
        with self.app.state.sessionmaker() as db:
            alert = Alert(participant_id=self.pid, kind=kind, category="disordered_eating", **kwargs)
            db.add(alert)
            db.commit()
            return alert.id

    def close_alert(self, alert_id):
        with self.app.state.sessionmaker() as db:
            db.get(Alert, alert_id).status = "closed"
            db.commit()


@pytest.fixture
def llm():
    server = FakeLLM()
    yield server
    server.gate.set()
    server.listener.close()


@pytest.fixture
def start(tmp_path, llm):
    @contextmanager
    def run(previous=None, **overrides):
        """previous: νέα «διεργασία» στην ίδια βάση, για το ίδιο παιδί."""
        settings = {"DATABASE_URL": f"sqlite:///{tmp_path / 'k3.sqlite'}", "MEAL_BACKDATE_DAYS": 6,
                    "PRESENTER_MODE": "live", "LLM_BASE_URL": llm.url, "LLM_MODEL": MODEL, "PRESENTER_TIMEOUT_SECONDS": 15, **overrides}
        app = build_app(**settings)
        try:
            with TestClient(app, raise_server_exceptions=False) as client:
                if previous is not None:
                    yield Session(app, client, previous.pid, previous.headers)
                else:
                    p, key = add_participant(app)
                    headers = login(client, key)
                    log_days(client, headers, 3)
                    yield Session(app, client, p.id, headers)
        finally:
            llm.gate.set()
            wait_idle(app)
            app.state.engine.dispose()
    return run


def is_krikri(texts):
    return len(texts) == 2 and set(texts) == set(KRIKRI.values())


def is_template(texts):
    return len(texts) == 2 and not set(texts) & set(KRIKRI.values())


# ---------- (α) άμεση απάντηση, (β) Krikri στο επόμενο GET ----------

def test_get_answers_at_once_while_the_llm_is_slow(start, llm):
    llm.gate.clear()
    with start() as s:
        for _ in range(3):
            assert is_template(s.get())
            assert s.last_shown() == [("template", "pending")] * 2
        assert wait_until(lambda: len(llm.requests) == 1)
        assert len(llm_threads()) == 1 and s.outcomes() == []          # η κλήση είναι ακόμη σε εξέλιξη
        assert len(s.records()) == 1


def test_next_get_shows_the_validated_krikri_text(start, llm):
    with start() as s:
        template = s.get_and_wait()
        assert is_template(template) and s.outcomes() == ["llm", "llm"]
        before = s.records()
        assert [p["generated"]["text"] for p in before[0]] == [llm.texts[n] for n in _nutrients(llm)]
        assert [p["shown_text"] for p in before[0]] == template        # παραγωγή ≠ εμφάνιση

        first = s.client.get(FEEDBACK, headers=s.headers).json()
        assert is_krikri([m["text"] for m in first["messages"]])
        assert s.last_shown() == [("llm", None)] * 2
        assert s.client.get(FEEDBACK, headers=s.headers).json() == first                  # ίδια ids και κείμενα
        assert [p["reused"] for p in s.rows("feedback_presented")] == [False, False, True]
        after = s.records()
        assert len(after) == 2 and after[0] == before[0]               # το ιστορικό του τι εμφανίστηκε δεν αλλάζει
        assert all(p["source"] == "llm" and p["llm_output_hashes"] and "generated" not in p for p in after[1])

        s.add_alert(kind="operational")                                # νέος υπολογισμός, ίδια μηνύματα
        assert is_krikri(s.get_and_wait()) and len(s.records()) == 3
        assert len(llm.requests) == 2                                  # καμία νέα παραγωγή


def _nutrients(llm):
    users = [json.loads(body)["messages"][1]["content"] for _, body in llm.requests]
    return [next(n for n in KRIKRI if f"συστατικό: {n}\n" in u) for u in users]


def test_other_model_does_not_reuse_the_old_text(start, llm):
    with start() as s:
        s.get_and_wait()
        assert is_krikri(s.get())
        with start(previous=s, LLM_MODEL="another-model") as s2:
            assert is_template(s2.get_and_wait()) and len(llm.requests) == 4
        with start(previous=s, LLM_BASE_URL="", LLM_MODEL="") as s3:
            assert is_template(s3.get()) and s3.last_shown() == [("template", "no_client")] * 2


# ---------- (γ) busy / timeout / σφάλμα δεν είναι τελικά, και το όριο τηρείται ----------

def fail_with(llm, outcome):
    if outcome == "timeout":
        llm.gate.clear()
    else:
        llm.fail = True


def recover(llm):
    llm.fail = False
    llm.gate.set()


FAST_FAIL = {"PRESENTER_TIMEOUT_SECONDS": 0.3, "PRESENTER_RETRY_INTERVAL_SECONDS": 0}


@pytest.mark.parametrize("outcome", ["timeout", "error"])
def test_failure_is_not_final(start, llm, outcome):
    with start(**FAST_FAIL) as s:
        fail_with(llm, outcome)
        assert is_template(s.get_and_wait()) and s.outcomes() == [outcome] * 2
        recover(llm)
        assert is_template(s.get_and_wait())                           # νέα προσπάθεια
        assert is_krikri(s.get()) and s.outcomes() == [outcome] * 2 + ["llm"] * 2


@pytest.mark.parametrize("outcome", ["timeout", "error"])
@pytest.mark.parametrize("limit", [1, 3])
def test_attempt_limit_per_message_and_day_also_after_restart(start, llm, outcome, limit):
    with start(**FAST_FAIL, PRESENTER_MAX_ATTEMPTS=limit) as s:
        fail_with(llm, outcome)
        for _ in range(limit + 2):
            assert is_template(s.get_and_wait())
        assert set(Counter(_nutrients(llm)).values()) == {limit} and len(llm.requests) == 2 * limit
        assert s.last_shown() == [("template", outcome)] * 2
        recover(llm)
        assert is_template(s.get_and_wait())                           # μετά το όριο μένει το σταθερό κείμενο
        with start(previous=s, **FAST_FAIL, PRESENTER_MAX_ATTEMPTS=limit) as restarted:
            assert is_template(restarted.get_and_wait())               # οι προσπάθειες είναι στη βάση, όχι στη μνήμη
        assert len(llm.requests) == 2 * limit


def test_attempts_of_another_day_do_not_count(start, llm, monkeypatch):
    with start(**FAST_FAIL, PRESENTER_MAX_ATTEMPTS=1) as s:
        llm.fail = True
        s.get_and_wait()
        with s.app.state.sessionmaker() as db:
            rows = feedback_service._attempts(db, s.pid, feedback_service.local_today(s.app.state.settings.tz, utcnow()))
            assert [len(r) for r in rows.values()] == [1, 1]
            tomorrow = feedback_service.local_today(s.app.state.settings.tz, utcnow()) + timedelta(days=1)
            assert feedback_service._attempts(db, s.pid, tomorrow) == {}


def test_minimum_interval_between_attempts(start, llm):
    llm.fail = True
    with start(PRESENTER_RETRY_INTERVAL_SECONDS=1.5) as s:
        s.get_and_wait()
        finished = time.monotonic()
        s.get_and_wait()
        assert time.monotonic() - finished < 1.4, "πολύ αργό μηχάνημα: το test δεν ελέγχει το διάστημα"
        assert len(llm.requests) == 2 and s.last_shown() == [("template", "error")] * 2
        recover(llm)
        time.sleep(1.6)
        assert is_template(s.get_and_wait()) and len(llm.requests) == 4
        assert is_krikri(s.get())


def test_busy_slot_is_not_final_and_does_not_use_up_attempts(start, llm):
    """Η μία ενεργή κλήση (K2) είναι πιασμένη: καμία κλήση, άρα όσα busy κι αν γίνουν δεν μετρούν στο όριο."""
    with start(PRESENTER_RETRY_INTERVAL_SECONDS=0, PRESENTER_MAX_ATTEMPTS=1) as s:
        llm.gate.clear()
        other = threading.Thread(target=lambda: s.app.state.presenter.client.generate(MESSAGES, 0.3, 10))
        other.start()
        assert wait_until(lambda: len(llm.requests) == 1)
        for _ in range(4):
            assert is_template(s.get_and_wait())
        assert s.outcomes() == ["busy"] * 8 and len(llm.requests) == 1
        llm.gate.set()
        other.join(5)
        assert is_template(s.get_and_wait())
        assert is_krikri(s.get()) and s.outcomes()[8:] == ["llm"] * 2


def test_full_queue_is_busy_and_not_final(start, llm):
    llm.gate.clear()
    with start(PRESENTER_MAX_PENDING=1) as s:
        assert is_template(s.get())
        assert s.last_shown() == [("template", "pending"), ("template", "busy")]
        llm.gate.set()
        wait_idle(s.app)
        assert len(llm.requests) == 1
        s.get_and_wait()                                               # το 1ο μήνυμα έτοιμο, το 2ο ξεκινά τώρα
        assert s.last_shown() == [("llm", None), ("template", "pending")]
        assert is_krikri(s.get()) and len(llm.requests) == 2


# ---------- (δ) ασφάλεια τη στιγμή της εμφάνισης ----------

def test_alert_between_generation_and_display_hides_everything(start, llm):
    with start() as s:
        s.get_and_wait()
        assert s.outcomes() == ["llm", "llm"]                          # έτοιμο κείμενο, δεν έχει εμφανιστεί
        alert_id = s.add_alert()
        for _ in range(2):
            assert s.get() == []
        assert s.rows("feedback_presented")[-1]["shown"] == []
        s.close_alert(alert_id)
        assert is_krikri(s.get()) and len(llm.requests) == 2


def test_alert_after_krikri_was_already_shown_hides_everything(start):
    with start() as s:
        s.get_and_wait()
        assert is_krikri(s.get())
        s.add_alert()
        assert s.get() == []


def test_alert_committed_late_hides_everything(start):
    """Το alert γράφτηκε (created_at) πριν από το feedback_record αλλά έγινε commit μετά: οι χρόνοι μόνοι τους λένε
    «τίποτα δεν άλλαξε». Γι' αυτό η κατάσταση ασφαλείας διαβάζεται πάντα, όχι μόνο όταν υπάρχει αλλαγή."""
    with start() as s:
        s.get_and_wait()
        assert s.get()
        earlier = utcnow() - timedelta(hours=1)
        s.add_alert(created_at=earlier, updated_at=earlier)
        assert s.get() == []


def test_alert_during_generation_hides_the_result_and_stops_queued_jobs(start, llm):
    llm.gate.clear()
    with start() as s:
        s.get()
        assert wait_until(lambda: len(llm.requests) == 1)              # το 1ο μήνυμα παράγεται, το 2ο περιμένει
        s.add_alert()
        assert s.get() == []
        llm.gate.set()
        wait_idle(s.app)
        assert len(llm.requests) == 1                                  # με ανοιχτό alert το LLM δεν καλείται
        assert s.get() == [] and s.outcomes() == ["llm"]


def test_consent_withdrawn_during_generation_stores_nothing(start, llm):
    llm.gate.clear()
    with start() as s:
        s.get()
        assert wait_until(lambda: len(llm.requests) == 1)
        with s.app.state.sessionmaker() as db:
            db.get(Participant, s.pid).active = False
            db.commit()
        llm.gate.set()
        wait_idle(s.app)
        assert len(llm.requests) == 1 and s.outcomes() == []
        assert all("generated" not in p for record in s.records() for p in record)


# ---------- (ε) καμία διπλή παραγωγή ----------

def test_concurrent_gets_start_one_generation_per_message(start, llm):
    llm.gate.clear()
    with start(PRESENTER_RETRY_INTERVAL_SECONDS=0) as s:
        with ThreadPoolExecutor(8) as pool:
            responses = list(pool.map(lambda _: s.client.get(FEEDBACK, headers=s.headers), range(8)))
        assert all(r.status_code == 200 and is_template([m["text"] for m in r.json()["messages"]]) for r in responses)
        llm.gate.set()
        wait_idle(s.app)
        assert sorted(_nutrients(llm)) == sorted(KRIKRI) and s.outcomes() == ["llm", "llm"]
        assert is_krikri(s.get_and_wait()) and len(llm.requests) == 2


def test_job_does_nothing_if_another_generation_finished_meanwhile(start, llm):
    """Ένα αίτημα διάβασε τη βάση πριν τελειώσει η παραγωγή και ζητά δουλειά αφού τελείωσε."""
    with start(PRESENTER_RETRY_INTERVAL_SECONDS=0) as s:
        presenter, captured = s.app.state.presenter, []
        real = feedback_service._generation_job

        def capture(*args):
            captured.append(args)
            return real(*args)
        with pytest.MonkeyPatch.context() as m:
            m.setattr(feedback_service, "_generation_job", capture)
            s.get_and_wait()
        assert len(captured) == len(llm.requests) == 2
        with s.app.state.sessionmaker() as db:
            for args in captured:
                real(db, presenter, *args[2:])()                       # ίδια δουλειά, με το παλιό seen=0
        assert len(llm.requests) == 2 and s.outcomes() == ["llm", "llm"]


def test_reservations_are_released_if_the_request_fails(start, llm, monkeypatch):
    with start() as s:
        def fail(*args, **kwargs):
            raise RuntimeError("database error")
        with monkeypatch.context() as m:
            m.setattr(feedback_service, "_view_from_record", fail)
            assert s.client.get(FEEDBACK, headers=s.headers).status_code == 500
        assert s.app.state.presenter.jobs.pending_count() == 0 and llm.requests == []
        s.get_and_wait()
        assert is_krikri(s.get())


# ---------- 5. επανεκκίνηση ----------

def test_lost_jobs_start_again_after_restart(start, llm):
    """Οι δουλειές της πρώτης «διεργασίας» δεν ξεκινούν ποτέ (χάθηκαν). Το επόμενο GET τις ζητά ξανά, χωρίς αναμονή."""
    with start() as s:
        s.app.state.presenter.jobs.start = lambda key, job: s.app.state.presenter.jobs.release(key)
        assert is_template(s.get()) and llm.requests == []
        with start(previous=s) as restarted:
            assert is_template(restarted.get_and_wait()) and len(llm.requests) == 2
            assert is_krikri(restarted.get())


# ---------- (στ) validator, 6. audit ----------

@pytest.mark.parametrize("bad", ["Φάε δύο μερίδες την ημέρα για {}.", "Για {} δοκίμασε τροφές με λίγες θερμίδες.",
                                 "Έχεις έλλειψη, χρειάζεσαι {}.", "Eat more {} every day with your meals!"])
def test_text_rejected_by_the_validator_is_never_shown_or_stored(start, llm, bad):
    llm.texts = {n: bad.format(n) for n in KRIKRI}
    with start(PRESENTER_RETRY_INTERVAL_SECONDS=0) as s:
        for _ in range(4):
            assert is_template(texts := s.get_and_wait()) and not set(texts) & set(llm.texts.values())
        assert s.outcomes() == ["validator", "validator"]              # τελικό για τη μέρα: ίδιο prompt και seed
        assert len(llm.requests) == 2 and s.last_shown() == [("template", "validator")] * 2
        assert all(p["llm_failures"] and p["llm_output_hashes"] for p in s.rows("feedback_generation"))
        stored = json.dumps([s.records(), s.rows("feedback_generation"), s.rows("feedback_presented")],
                            ensure_ascii=False)
        assert not any(t in stored for t in llm.texts.values())


def test_unexpected_error_in_the_presenter_counts_as_an_attempt(start, llm, monkeypatch):
    """Σφάλμα του δικού μας κώδικα μετά την απάντηση: δεν επαναλαμβάνεται χωρίς όριο."""
    def broken(text):
        raise RuntimeError("SECRET " + text)
    monkeypatch.setattr(krikri_presenter, "clean_output", broken)
    with start(PRESENTER_RETRY_INTERVAL_SECONDS=0, PRESENTER_MAX_ATTEMPTS=2) as s:
        for _ in range(4):
            assert is_template(s.get_and_wait())
        assert s.outcomes() == ["error"] * 4 and len(llm.requests) == 4
        assert {p["llm_error"] for p in s.rows("feedback_generation")} == {"unexpected error: RuntimeError"}


def test_audit_has_what_was_shown_and_hashes_but_no_texts(start, llm):
    with start() as s:
        template = s.get_and_wait()
        krikri = s.get()
        shown, generations = s.rows("feedback_presented"), s.rows("feedback_generation")
        assert [[x["source"] for x in p["shown"]] for p in shown] == [["template"] * 2, ["llm"] * 2]
        for texts, payload in zip((template, krikri), shown):
            assert [x["text_sha256"] for x in payload["shown"]] == [krikri_presenter._sha(t) for t in texts]
        assert [g["llm_output_hashes"] for g in generations] == [[krikri_presenter._sha(t)] for t in krikri]
        for g in generations:
            assert g["presenter_version"] == "0.3" and len(g["llm_prompt_hash"]) == len(g["message_key"]) == 64
            assert g["llm_model"] == MODEL and g["validator_version"] and g["prompt_version"] and g["lexicon_versions"]
        prompt = json.loads(llm.requests[0][1])["messages"]
        everything = json.dumps([shown, generations], ensure_ascii=False)
        for text in (*template, *krikri, *(m["content"] for m in prompt)):
            assert text not in everything
        assert all(m["content"] not in json.dumps(s.records(), ensure_ascii=False) for m in prompt)
