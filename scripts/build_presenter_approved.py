"""
Φτιάχνει το data/presenter_approved_el.json: τα κείμενα Krikri που ο γιατρός έκρινε «αποδεκτό ως έχει» και που μπορούν να
εμφανιστούν με PRESENTER_MODE=approved. Δεν καλεί μοντέλο.

    python3 scripts/build_presenter_approved.py                                    # φτιάχνει ή ανανεώνει τη λίστα
    python3 scripts/build_presenter_approved.py --approved-by "Όνομα, ιδιότητα" --date 2027-01-10

Κείμενο μπαίνει μόνο αν (1) κρίθηκε «αποδεκτό ως έχει», (2) το σταθερό κείμενο είναι ακόμη αυτό που είδε ο γιατρός και
(3) περνά τον σημερινό validator. Όσα μένουν έξω τυπώνονται με τον λόγο. Χωρίς --approved-by όλα μένουν ΠΡΟΣΧΕΔΙΟ και η
εφαρμογή δείχνει τα σταθερά κείμενα. Έγκριση που υπάρχει ήδη μένει μόνο για ίδιο hash και ίδιο κείμενο.
"""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]

from ai_pipeline.presentation.approved import APPROVED_PATH, approval_hash                    # noqa: E402
from ai_pipeline.presentation.krikri_presenter import KrikriPresenter                         # noqa: E402
from ai_pipeline.presentation.prompts import age_band                                         # noqa: E402
from ai_pipeline.presentation.safety_validator import VALIDATOR_VERSION, validate_child_text   # noqa: E402
from ai_pipeline.presentation.templates import TEMPLATES_VERSION                              # noqa: E402
from ai_pipeline.text.krikri_client import ScriptedClient                                     # noqa: E402
from eval_krikri_presenter import STATUS_EL, app_inputs                                       # noqa: E402
from rule_engine.data_loader import load_reference_values                                     # noqa: E402

REVIEW = ROOT / "docs" / "results" / "krikri_review_2026-12" / "messages_review.csv"
OK = "αποδεκτό ως έχει"


def build(review: Path = REVIEW, old: Optional[dict] = None) -> tuple[dict, list[tuple[str, str]]]:
    presenter = KrikriPresenter(ScriptedClient([]))              # μόνο για prepare: δεν καλείται ποτέ
    inputs = {(i.decision.rule_id, STATUS_EL[i.decision.status.value], age_band(i.age)): i
              for i in app_inputs(presenter, load_reference_values(ROOT / "data" / "efsa_drv.csv"))}
    kept = {(e["hash"], e["text"]): e for e in (old or {}).get("entries", ()) if e.get("approved_by")}
    entries, left_out = [], []
    with review.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            item = inputs.get((r["rule"].split(" ")[0], r["state"], r["age"]))
            if r["verdict"] != OK:
                left_out.append((r["id"], f"κρίση: {r['verdict']}"))
                continue
            if item is None:
                left_out.append((r["id"], "η εφαρμογή δεν βγάζει πια αυτή την κατάσταση"))
                continue
            fixed = presenter.prepare(item.decision, None, item.age).text
            check = validate_child_text(r["krikri_text"], item.decision)
            if fixed != r["fixed_text"]:
                left_out.append((r["id"], "άλλαξε το σταθερό κείμενο μετά την κρίση"))
            elif not check.passed:
                left_out.append((r["id"], "νέος κανόνας: " + ", ".join(sorted(check.codes))))
            else:
                h = approval_hash(item.decision, fixed, item.age)
                before = kept.get((h, r["krikri_text"]), {})
                entries.append({"review_id": r["id"], "rule_id": item.decision.rule_id,
                                "status_id": item.decision.status.value, "age_band": r["age"], "fixed_text": fixed,
                                "text": r["krikri_text"], "hash": h, "verdict": r["verdict"],
                                "status": before.get("status", "ΠΡΟΣΧΕΔΙΟ"), "approved_by": before.get("approved_by", ""),
                                "approved_date": before.get("approved_date", "")})
    return {"version": "presenter-approved-0.1", "review_file": str(review.relative_to(ROOT)) if review.is_relative_to(ROOT) else review.name,
            "templates_version": TEMPLATES_VERSION, "validator_version": VALIDATOR_VERSION, "entries": entries}, left_out


def main(argv: Optional[list[str]] = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--approved-by", help="ποιος εγκρίνει (το γράφει ο υπεύθυνος του έργου, ποτέ αυτόματα)")
    p.add_argument("--date", type=date.fromisoformat, help="ημερομηνία έγκρισης, ΕΕΕΕ-ΜΜ-ΗΗ")
    p.add_argument("--out", type=Path, default=APPROVED_PATH)
    args = p.parse_args(argv)
    if bool(args.approved_by and args.approved_by.strip()) != bool(args.date):
        p.error("τα --approved-by και --date πάνε μαζί")
    old = json.loads(args.out.read_text(encoding="utf-8")) if args.out.is_file() else None
    doc, left_out = build(old=old)
    if args.date:
        for e in doc["entries"]:
            e.update(status="ΕΓΚΕΚΡΙΜΕΝΟ", approved_by=args.approved_by.strip(), approved_date=args.date.isoformat())
    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    signed = sum(bool(e["approved_by"]) for e in doc["entries"])
    print(f"{len(doc['entries'])} κείμενα στη λίστα, {signed} με έγκριση → {args.out}")
    for n, why in left_out:
        print(f"  έξω #{n}: {why}")


if __name__ == "__main__":
    main()
