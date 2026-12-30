#!/usr/bin/env python3
"""
scripts/build_olivegemma_label_map.py — regenerate data/olivegemma_label_map.csv against the real food_ids.

OliveGemma answers with an English dish name (a "label"). The map says which PYRAMID food stands for each label.

Label vocabulary = the labels already in data/olivegemma_label_map.csv (any earlier format: column `label` or
`olivegemma_label`) + every label named in data/food_selection.csv (column olivegemma_labels) + the labels of
data/missing_dishes.csv + the 216 classes of data/olivegemma_classes.csv (Zaridis et al. 2026, arXiv:2608.03428, Table 5:
what the model was trained on). New labels are added by naming them in food_selection.csv.

Every one of the 216 classes must have a food, so that whatever the model recognises can also be picked from the list;
otherwise the build stops. A class whose food is only the closest one (column `match`) says so in the note.

Each label maps to the food that names it in food_selection.csv. A label with no food gets an empty food_id and a note
(the dish is in missing_dishes.csv, or no food in the selection). A label named by two foods stops the build.

Output columns: label, food_id, note   (labels normalised like the app: lower case, single spaces; sorted)
Usage:  python scripts/build_olivegemma_label_map.py [--data-dir data] [--check]
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.food_data import normalise_label  # noqa: E402  (same normalisation as the loader and the app)

HEADER = ("label", "food_id", "note")


def _read(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def _split(text: str) -> list[str]:
    return [normalise_label(t) for t in text.split(";") if t.strip()]


def build(data: Path) -> str:
    selection = _read(data / "food_selection.csv")
    missing = _read(data / "missing_dishes.csv")
    previous = _read(data / "olivegemma_label_map.csv")

    owner: dict[str, str] = {}
    for r in selection:
        for label in _split(r["olivegemma_labels"]):
            if owner.setdefault(label, r["food_id"]) != r["food_id"]:
                raise SystemExit(f"label {label!r} is named by {owner[label]} and {r['food_id']}")
    missing_dish = {label: r["dish_el"] for r in missing for label in _split(r["olivegemma_labels"])}

    classes = {normalise_label(r["label"]): r for r in _read(data / "olivegemma_classes.csv")}
    if without := sorted(set(classes) - set(owner)):
        raise SystemExit(f"OliveGemma classes without a food in food_selection.csv: {without}")

    vocabulary = set(owner) | set(missing_dish)
    vocabulary |= {normalise_label(r.get("label") or r.get("olivegemma_label") or "") for r in previous}
    vocabulary.discard("")

    rows = []
    for label in sorted(vocabulary):
        if label in owner:
            closest = classes.get(label, {}).get("match") == "closest"
            rows.append({"label": label, "food_id": owner[label],
                         "note": "closest food, dietitian check" if closest else ""})
        elif label in missing_dish:
            rows.append({"label": label, "food_id": "",
                         "note": f"no match: {missing_dish[label]} has no source dish (data/missing_dishes.csv)"})
        else:
            rows.append({"label": label, "food_id": "", "note": "no match: no food in data/food_selection.csv"})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=HEADER, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Regenerate data/olivegemma_label_map.csv")
    ap.add_argument("--data-dir", type=Path, default=ROOT / "data")
    ap.add_argument("--check", action="store_true", help="compare with the file on disk; write nothing")
    args = ap.parse_args(argv)
    out = args.data_dir / "olivegemma_label_map.csv"
    text = build(args.data_dir)
    if args.check:
        same = out.exists() and out.read_text(encoding="utf-8") == text
        print("up to date" if same else f"stale: {out}")
        return 0 if same else 1
    out.write_text(text, encoding="utf-8")
    n = text.count("\n") - 1
    unmatched = sum(1 for line in text.splitlines()[1:] if ",," in line)
    print(f"wrote {out} ({n} labels, {unmatched} without a food)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
