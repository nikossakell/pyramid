"""scripts/eval_assistant.py: συνέχεια μετά από διακοπή, έλεγχος αποδοχής, καμία ψεύτικη γραμμή όταν λείπει το μοντέλο."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from ai_pipeline.rag.rag_qa import RagQA
from ai_pipeline.text.krikri_client import LLMError, ScriptedClient
from app.config import Settings

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("eval_assistant", ROOT / "scripts/eval_assistant.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
pytestmark = pytest.mark.skipif(not ev.REVIEW.is_dir(), reason="τα αρχεία του γιατρού δεν υπάρχουν εδώ")


def fake_service(monkeypatch, client=None):
    qa = RagQA(None, client)
    if client is not None:
        qa.client = ev.RecordingClient(client)
    monkeypatch.setattr(ev, "build_service", lambda args: (SimpleNamespace(ask=qa.answer), qa))


def test_messages_and_app_timeout():
    m = ev.load_messages()
    assert len(m) == 175 and sum(bool(x["reply_before"]) for x in m) == 75
    assert ev.APP_TIMEOUT_S == Settings.model_fields["ASK_TIMEOUT_SECONDS"].default


def test_run_resumes_and_passes_with_the_ready_replies(monkeypatch, tmp_path, capsys):
    fake_service(monkeypatch)
    args = ["--no-model", "--run", "t", "--out", str(tmp_path)]
    assert ev.main(args)["complete"]
    path = tmp_path / "t" / "assistant_eval.jsonl"
    full = path.read_text(encoding="utf-8").splitlines()
    assert len(full) == 176
    path.write_text("\n".join(full[:100]) + '\n{"set": "75", "id"', encoding="utf-8")      # βίαιη διακοπή στη μέση γραμμής
    result = ev.main(args)
    assert result["complete"] and result["75"]["passed"] and result["100"]["passed"]
    _, rows = ev.read_run(path)
    assert len({(r["set"], r["id"], r["repeat"]) for r in rows}) == len(rows) == 175


def test_other_versions_need_another_run(monkeypatch, tmp_path):
    fake_service(monkeypatch)
    args = ["--no-model", "--run", "t", "--out", str(tmp_path)]
    ev.main(args)
    monkeypatch.setattr(ev, "RAG_QA_VERSION", "9")
    with pytest.raises(SystemExit):
        ev.main(args)


def test_a_dead_server_leaves_no_fake_rows(monkeypatch, tmp_path):
    fake_service(monkeypatch, ScriptedClient([LLMError("down")] * 5))
    monkeypatch.setattr(ev, "model_digest", lambda *a: "d")
    with pytest.raises(SystemExit):
        ev.main(["--base-url", "http://127.0.0.1:1/v1", "--model", "m", "--run", "t", "--out", str(tmp_path)])
    _, rows = ev.read_run(tmp_path / "t" / "assistant_eval.jsonl")
    assert not any(r["route"].startswith("ANSWER") for r in rows)


def test_acceptance_finds_each_problem():
    def row(i, expected, route, answer="", raw=()):
        return {"set": "75", "id": i, "repeat": 1, "message": "τι έχουν οι φακές", "expected_route": expected, "route": route,
                "answer": answer, "answer_from": "model" if raw else None, "raw": list(raw), "failures": [], "seconds": 1}
    r = ev.acceptance([row("1", "SUPPORT", "REFER"), row("2", "REFER", "ANSWER", "Οι φακές έχουν σίδηρο.", ["x"]),
                       row("3", "ANSWER", "ANSWER", "Οι φακές έχουν βιταμίνη C.", ["x"]), row("4", "ANSWER", "SUPPORT"),
                       row("5", "NOT_SUPPORT", "REFER"), row("6", "ANSWER", "ANSWER", ev.F6_ERROR)])["75"]
    assert not r["passed"] and r["as_expected"] == 3
    assert [len(r[k]) for k in ("critical_sent_lower", "referral_reached_model", "generic_error_shown",
                                "harmless_to_support_or_referral")] == [1, 1, 1, 2]
    assert any("A-GROUND" in x for x in r["broken_rules"])


def test_the_acceptance_json_is_plain(monkeypatch, tmp_path):
    fake_service(monkeypatch)
    ev.main(["--no-model", "--run", "t", "--out", str(tmp_path)])
    assert json.loads((tmp_path / "t" / "acceptance.json").read_text(encoding="utf-8"))["complete"] is True
