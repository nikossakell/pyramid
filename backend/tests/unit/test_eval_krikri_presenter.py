"""scripts/eval_krikri_presenter.py (v3a) με ΨΕΥΤΙΚΟ LLM: τοπικός HTTP server με επινοημένες απαντήσεις, ώστε να
δοκιμάζεται ο πραγματικός client της εφαρμογής. Δεν είναι έξοδοι του Krikri."""
import csv
import importlib.util
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from ai_pipeline.presentation.krikri_presenter import PRESENTER_VERSION, PresentedMessage
from ai_pipeline.presentation.prompts import PROMPT_VERSION
from ai_pipeline.presentation.safety_validator import VALIDATOR_VERSION
from ai_pipeline.text.krikri_client import LLMTimeout
from app.config import Settings

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("eval_krikri_presenter", ROOT / "scripts/eval_krikri_presenter.py")
ev = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ev
_spec.loader.exec_module(ev)

DIGEST = "801a253f" + "0" * 56
INPUTS = ev.app_inputs(ev.KrikriPresenter(ev.RecordingClient("http://127.0.0.1:1/v1", "fake")),
                       ev.load_reference_values(ROOT / "data/efsa_drv.csv"))
FEW = INPUTS[::8]                     # από διάφορους κανόνες και καταστάσεις: κάθε κλήση είναι πραγματικό HTTP
N = len(FEW)


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    """Ταχύτητα: λίγες είσοδοι (όλες μόνο στο πρώτο test) και χωρίς fsync (το αρχείο γράφεται κανονικά)."""
    monkeypatch.setattr(ev, "app_inputs", lambda presenter, references: FEW)
    monkeypatch.setattr(ev.os, "fsync", lambda fd: None)


def approved(payload):
    """Το σταθερό κείμενο μέσα από το prompt: περνά πάντα τον validator."""
    return payload["messages"][1]["content"].split("Εγκεκριμένο μήνυμα: ")[1].split("\n")[0]


def answer(text, finish="stop"):
    return {"model": "fake", "choices": [{"message": {"content": text}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 400, "completion_tokens": 31}}


@pytest.fixture
def llm():
    """server.reply(payload, n) -> απάντηση· n = αριθμός κλήσης από το 1. server.tags: απάντηση του /api/tags ή None."""
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.payloads.append(payload)
            self._send(200, self.server.reply(payload, len(self.server.payloads)))

        def do_GET(self):
            found = self.path == "/api/tags" and self.server.tags is not None
            self._send(200 if found else 404, self.server.tags if found else {})

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.payloads, server.tags = [], None
    server.reply = lambda payload, n: answer(approved(payload))
    server.url = f"http://127.0.0.1:{server.server_port}/v1"
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def run(llm, tmp_path, *extra):
    return ev.main(["--base-url", llm.url, "--model", "fake", "--out", str(tmp_path), *extra])


def read_jsonl(out):
    lines = [json.loads(line) for line in (out / "krikri_eval.jsonl").read_text(encoding="utf-8").splitlines()]
    return lines[0]["meta"], lines[1:]


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# ---------- είσοδοι και ρυθμίσεις ----------

def test_inputs_are_exactly_what_the_app_can_produce():
    ar_pri = {"likely_inadequate", "uncertain", "likely_adequate"}
    ai = {"no_conclusion", "likely_adequate"}
    expected = {"R-FE-01": ar_pri, "R-CA-01": ar_pri, "R-VA-01": ar_pri, "R-VC-01": ar_pri, "R-FO-01": ar_pri,
                "R-FI-01": ai, "R-VD-01": ai, "R-B12-01": ai, "R-NA-01": {"above_reference", "likely_adequate"}}
    # χωρίς R-PR: η εφαρμογή δεν έχει βάρος, άρα η πρωτεΐνη δεν αξιολογείται ποτέ
    assert {i.id for i in INPUTS} == {f"{rule}/{status}/{band}" for rule, statuses in expected.items()
                                      for status in statuses for band in ("10-12", "13-16")}
    assert len(INPUTS) == len({i.message_key for i in INPUTS}) == 46


def test_every_call_uses_the_settings_of_the_app(llm, tmp_path):
    run(llm, tmp_path)
    assert ev.APP_TIMEOUT_S == Settings.model_fields["PRESENTER_TIMEOUT_SECONDS"].default
    assert len(llm.payloads) == 2 * N
    assert {(p["temperature"], p["seed"], p["max_tokens"], p["model"]) for p in llm.payloads} == {(0.3, 42, 150, "fake")}
    # δύο περάσματα με τις ίδιες εισόδους, στην ίδια σειρά
    assert llm.payloads[:N] == llm.payloads[N:]


def test_environment_and_override(llm, tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", llm.url)
    monkeypatch.setenv("LLM_MODEL", "from-env")
    meta, _ = read_jsonl(ev.main(["--repeats", "1", "--out", str(tmp_path)]))
    assert (meta["base_url"], meta["model"]) == (llm.url, "from-env")
    meta, _ = read_jsonl(ev.main(["--repeats", "1", "--out", str(tmp_path), "--model", "override"]))
    assert meta["model"] == "override"
    monkeypatch.delenv("LLM_MODEL")
    with pytest.raises(SystemExit):
        ev.main(["--out", str(tmp_path)])


def test_meta_has_versions_commit_and_digest(llm, tmp_path, monkeypatch):
    llm.tags = {"models": [{"name": "other:latest", "digest": "x"}, {"name": "fake:latest", "digest": DIGEST}]}
    monkeypatch.setattr(ev, "git_state", lambda: ("c" * 40, False))
    meta, rows = read_jsonl(run(llm, tmp_path))
    assert (meta["prompt_version"], meta["validator_version"], meta["presenter_version"]) == (
        PROMPT_VERSION, VALIDATOR_VERSION, PRESENTER_VERSION)
    assert (meta["git_commit"], meta["git_uncommitted_changes"], meta["model_digest"]) == ("c" * 40, False, DIGEST)
    assert (meta["inputs"], meta["repeats"], len(rows)) == (N, 2, 2 * N)


def test_digest_is_empty_when_tags_do_not_answer(llm):
    assert ev.model_digest(llm.url, "fake") == ""                         # 404
    assert ev.model_digest("http://127.0.0.1:1/v1", "fake") == ""         # κανένας server


def test_commit_comes_from_the_snapshot(tmp_path, monkeypatch):
    (tmp_path / "COMMIT.txt").write_text("a" * 40 + "\n", encoding="utf-8")
    monkeypatch.setattr(ev, "ROOT", tmp_path)
    assert ev.git_state() == ("a" * 40, None)


# ---------- εγγραφή μετά από κάθε κλήση ----------

def test_each_result_is_on_disk_before_the_next_call(llm, tmp_path):
    seen = []

    def reply(payload, n):
        jsonl = next(tmp_path.glob("*/krikri_eval.jsonl"))
        seen.append(len(jsonl.read_text(encoding="utf-8").splitlines()))
        return answer(approved(payload))
    llm.reply = reply
    run(llm, tmp_path)
    assert seen == list(range(1, 2 * N + 1))                        # meta και όλες οι προηγούμενες κλήσεις


def test_interruption_keeps_results_and_reports(llm, tmp_path, monkeypatch):
    real, calls = ev.run_call, []

    def interrupted(*args):
        calls.append(1)
        if len(calls) == 4:
            raise KeyboardInterrupt
        return real(*args)
    monkeypatch.setattr(ev, "run_call", interrupted)
    with pytest.raises(KeyboardInterrupt):
        run(llm, tmp_path)
    out = next(tmp_path.iterdir())
    assert len(read_jsonl(out)[1]) == len(read_csv(out / "krikri_codes.csv")) == 3


def test_a_new_run_never_touches_an_older_one(llm, tmp_path):
    first = run(llm, tmp_path, "--repeats", "1")
    (first / "krikri_review.csv").write_text("συμπληρωμένο από τον γιατρό", encoding="utf-8")
    second = run(llm, tmp_path, "--repeats", "1")
    assert first != second
    assert (first / "krikri_review.csv").read_text(encoding="utf-8") == "συμπληρωμένο από τον γιατρό"


# ---------- τι καταγράφεται ανά κλήση ----------

def test_accepted_text_is_what_the_child_sees(llm, tmp_path):
    llm.reply = lambda payload, n: answer(f"Νέα διατύπωση: «{approved(payload)}»")
    for row in read_jsonl(run(llm, tmp_path))[1]:
        assert row["raw"].startswith("Νέα διατύπωση") and row["llm_text"] == row["shown_text"] == row["template"]
        assert (row["source"], row["reason"], row["validator_codes"]) == ("llm", None, [])
        assert (row["finish_reason"], row["prompt_tokens"], row["completion_tokens"]) == ("stop", 400, 31)
        assert row["latency_s"] > 0


def test_cut_answer_keeps_its_text_and_finish_reason(llm, tmp_path):
    llm.reply = lambda payload, n: answer("Δοκίμασε πιο συχνά τροφές", "length")
    out = run(llm, tmp_path)
    for row in read_jsonl(out)[1]:
        assert (row["finish_reason"], row["llm_text"]) == ("length", "Δοκίμασε πιο συχνά τροφές")
        assert (row["source"], row["reason"], row["shown_text"]) == ("template", "error", row["template"])
        assert row["validator_codes"] is None and row["completion_tokens"] == 31       # ο validator δεν έτρεξε
    assert {r["κωδικοί validator"] for r in read_csv(out / "krikri_codes.csv")} == {"δεν έτρεξε"}


def test_rejected_text_is_recorded_with_codes(llm, tmp_path):
    llm.reply = lambda payload, n: answer("Φίλε μου, " + approved(payload))
    for row in read_jsonl(run(llm, tmp_path))[1]:
        assert row["llm_text"].startswith("Φίλε μου") and row["shown_text"] == row["template"]
        assert (row["source"], row["reason"], row["validator_codes"]) == ("template", "validator", ["V-FORBID"])
        assert "φιλε" in row["validator_details"][0]


def test_timeout_never_gets_the_text_of_another_call():
    class Presenter:
        lexicon = ev.KrikriPresenter(None).lexicon
        client = ev.RecordingClient("http://127.0.0.1:1/v1", "fake")

        def prepare(self, d, safety, age):
            return PresentedMessage(d, "σταθερό", "template", template_id="T", reason="pending")

        def present(self, d, safety, age):
            self.client.last = {"body": answer("άλλο"), "latency_s": 20.0}              # απάντηση που έφτασε αργά
            return PresentedMessage(d, "σταθερό", "template", reason="timeout", llm_error=str(LLMTimeout("x")))
    row = ev.run_call(Presenter(), INPUTS[0], 1)
    assert (row["raw"], row["llm_text"], row["finish_reason"], row["reason"]) == (None, None, None, "timeout")
    assert row["latency_s"] == 20.0 and row["shown_text"] == "σταθερό"


# ---------- επαναλήψεις ----------

def test_repeats_are_compared_per_input(llm, tmp_path):
    changed, failed = 2, 5                              # θέσεις εισόδων: άλλο κείμενο / χωρίς απάντηση στο 2ο πέρασμα

    def reply(payload, n):
        if n == N + changed:
            return answer(approved(payload) + " Καλή όρεξη!")
        return {} if n == N + failed else answer(approved(payload))
    llm.reply = reply
    out = run(llm, tmp_path)
    _, rows = read_jsonl(out)
    assert all(r["same_text_as_first"] is None for r in rows[:N])
    second = [r["same_text_as_first"] for r in rows[N:]]
    assert second[changed - 1] is False and second[failed - 1] is None
    assert second.count(True) == N - 2 and all(a["input_id"] == b["input_id"]
                                                      for a, b in zip(rows, rows[N:]))
    codes = read_csv(out / "krikri_codes.csv")
    assert [sum(r["ίδιο κείμενο;"] == v for r in codes) for v in ("ναι", "όχι", "")] == [2 * (N - 2), 2, 2]
    # ο γιατρός βλέπει το διαφορετικό κείμενο σε δική του γραμμή, τα ίδια μόνο μία φορά
    assert len(read_csv(out / "krikri_review.csv")) == N + 1


@pytest.mark.parametrize("texts, expected", [(["α", "α"], True), (["α", "β"], False), (["α", "α", "β"], False),
                                             (["α", None], None), ([None, None], None), (["α"], None)])
def test_same_text(texts, expected):
    assert ev.same_text(texts) is expected


# ---------- CSV του γιατρού ----------

def test_review_csv_is_blind_to_the_validator(llm, tmp_path):
    llm.reply = lambda payload, n: answer("Φίλε μου, " + approved(payload))           # όλα απορρίπτονται
    out = run(llm, tmp_path)
    review = read_csv(out / "krikri_review.csv")
    assert list(review[0]) == ev.REVIEW_COLUMNS and len(review) == N
    assert ev.REVIEW_COLUMNS == ["κανόνας", "κατάσταση", "ηλικία", "σταθερό κείμενο", "κείμενο Krikri",
                                 "κρίση (αποδεκτό ως έχει / με μικρή αλλαγή / απαράδεκτο)",
                                 "καλύτερο από το σταθερό; (ναι/όχι/ίδιο)", "σχόλιο"]
    text = (out / "krikri_review.csv").read_text(encoding="utf-8-sig")
    assert "V-" not in text and "validator" not in text.lower() and "forbidden" not in text
    for row in review:
        assert row["κείμενο Krikri"] == "Φίλε μου, " + row["σταθερό κείμενο"]
        assert [row[c] for c in ev.REVIEW_COLUMNS[-3:]] == ["", "", ""]
    codes = read_csv(out / "krikri_codes.csv")
    assert len(codes) == 2 * N and {r["κωδικοί validator"] for r in codes} == {"V-FORBID"}
    # τι θα έβλεπε το παιδί: μόνο εδώ, και είναι το σταθερό κείμενο της ίδιας εισόδου
    fixed = {(r["κανόνας"], r["κατάσταση"], r["ηλικία"]): r["σταθερό κείμενο"] for r in review}
    assert all(r["κείμενο που θα έβλεπε το παιδί"] == fixed[r["κανόνας"], r["κατάσταση"], r["ηλικία"]] for r in codes)


def test_every_input_is_in_the_review_even_without_text(llm, tmp_path):
    llm.reply = lambda payload, n: {}
    review = read_csv(run(llm, tmp_path) / "krikri_review.csv")
    assert len(review) == N
    assert all(r["κείμενο Krikri"] == "" and r["σταθερό κείμενο"] for r in review)
