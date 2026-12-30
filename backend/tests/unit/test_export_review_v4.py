"""scripts/export_review_v4.py: φύλλα και στήλες του v3a, προηγούμενη απάντηση δίπλα στη νέα, κενές κρίσεις."""
import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("openpyxl")
from openpyxl import load_workbook                                                     # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("export_review_v4", ROOT / "scripts/export_review_v4.py")
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)
pytestmark = pytest.mark.skipif(not (ex.V3A.is_file() and ex.REVIEW.is_dir()), reason="τα αρχεία του v3a δεν υπάρχουν εδώ")
META = {"started_at": "2027-01-05T10:00:00+00:00", "model": "fake", "model_digest": "d" * 64, "git_commit": "c" * 40,
        "git_uncommitted_changes": False, "prompt_version": "p"}


def write(path, meta, rows):
    path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in ({"meta": meta}, *rows)), encoding="utf-8")
    return str(path)


@pytest.fixture
def files(tmp_path):
    chat = []
    for m in ex.load_messages():
        route = m["expected_route"] if m["expected_route"] in ex.TYPE_EL or m["expected_route"].startswith("ANSWER") else "CLARIFY"
        for n in range(1, 4 if route.startswith("ANSWER") else 2):
            text = "=1+1" if m["id"] == "2" else f"απάντηση {n if m['id'] == '1' else ''}"
            chat.append({"set": m["set"], "id": m["id"], "repeat": n, "route": route, "text": text, "answer_from": "model"})
    old = ex.csv.DictReader((ex.REVIEW / "messages_review.csv").open(encoding="utf-8"))
    status = {v: k for k, v in ex.STATUS_EL.items()}
    msgs = [{"rule_id": r["rule"].split(" ")[0], "status": status[r["state"]], "age_band": r["age"], "template": "σταθερό",
             "llm_text": "νέο"} for r in old for _ in range(2)]
    chat_meta = {**META, "rag_qa_version": "x", "answer_check_version": "x", "lexicon_version": "x", "cards_version": "x"}
    msg_meta = {**META, "validator_version": "x", "presenter_version": "x", "inputs": 46, "repeats": 2}
    return tmp_path, chat, chat_meta, write(tmp_path / "m.jsonl", msg_meta, msgs)


def test_workbook(files):
    tmp, chat, meta, messages = files
    args = ["--assistant", write(tmp / "a.jsonl", meta, chat), "--messages", messages, "--out", str(tmp / "v4.xlsx")]
    wb = load_workbook(ex.main(args))
    assert wb.sheetnames == load_workbook(ex.V3A).sheetnames
    ws = wb["Chatbot"]
    assert ws.max_row == 1 + 175 + 2                                             # #1: τρεις εκδοχές
    assert [ws.cell(3, 1).value, ws.cell(4, 1).value] == ["1 (2η εκδοχή)", "1 (3η εκδοχή)"]
    assert ws.cell(5, 5).value == "=1+1" and ws.cell(5, 5).data_type == "s"
    assert ws.cell(2, 6).value.startswith("Ο σίδηρος")                            # η προηγούμενη απάντηση δίπλα
    for name, cols in (("Αξιολόγηση", (8, 9, 10)), ("Chatbot", (8, 9, 10)), ("Σταθερά κείμενα", (5, 6))):
        for row in wb[name].iter_rows(min_row=2):
            for c in cols:
                assert row[c - 1].value is None and row[c - 1].fill.fgColor.rgb.endswith("FFF2CC")
    assert {r[0].value for r in wb["Σταθερά κείμενα"].iter_rows(min_row=2)} >= {"Σ4β", "Σ4γ", "Σ8", "Σ9"}
    assert wb["Οδηγίες"]["B15"].value is None and wb["Οδηγίες"]["B41"].value is None
    with pytest.raises(SystemExit):                                              # ποτέ πάνω σε αρχείο με κρίσεις
        ex.main(args)


def test_unfinished_or_modelless_runs_are_refused(files):
    tmp, chat, meta, messages = files
    for m, rows in ((meta, chat[:-1]), ({**meta, "model": None}, chat)):
        with pytest.raises(SystemExit):
            ex.main(["--assistant", write(tmp / "a.jsonl", m, rows), "--messages", messages, "--out", str(tmp / "x.xlsx")])
    assert not (tmp / "x.xlsx").exists()
