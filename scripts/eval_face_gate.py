#!/usr/bin/env python3
"""
scripts/eval_face_gate.py — Στάδιο Δ του face gate: μέτρηση με τον κώδικα της εφαρμογής, στα ~/datasets/external_v1/
και ~/datasets/external_v2/ (εκτός repo). Κανόνας: docs/decisions/2026-12-01_face_gate.txt, Απόφαση 17 (γράφτηκε ΠΡΙΝ
τρέξει).

Για κάθε εικόνα: Pillow + προσανατολισμός EXIF → RGB → κεντρικό τετράγωνο → min(448, πλευρά) BILINEAR → JPEG 85 →
PhotoPipeline.prepare() → YuNetFaceGate.score() (η ΙΔΙΑ συνάρτηση του server: δύο κλίμακες, yunet.py, NMS· κανένα δικό
του decode). Στα food του v2 τρέχει και το EnsembleFoodGate του server στην ίδια επεξεργασμένη εικόνα.

Επιλογή κατωφλίου ΜΟΝΟ στα food του v1· στο v2 μόνο αναφορά. Έξοδος: ΜΟΝΟ αριθμοί στο docs/results/face_gate_eval.csv
(καμία εικόνα, κανένα crop, καμία συντεταγμένη). Τα ονόματα των food με ψευδώς θετικό πρόσωπο ΜΟΝΟ στο τερματικό.

    ./venv/bin/python scripts/eval_face_gate.py
"""
import csv
import io
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image, ImageOps  # noqa: E402
from scipy.stats import beta  # noqa: E402

from ai_pipeline.vision.content_filter import EnsembleFoodGate  # noqa: E402
from ai_pipeline.vision.face_gate import YuNetFaceGate, _open_rgb  # noqa: E402
from app.config import Settings  # noqa: E402
from app.services.photo_pipeline import PhotoPipeline  # noqa: E402

DATA = Path.home() / "datasets"
V1, V2 = DATA / "external_v1", DATA / "external_v2"
V1_SPLITS, V2_SPLITS = ("external_tune", "external_test"), ("external_test_v2",)
KAGGLE_SCORES = ROOT / "docs" / "results" / "food_gate_v2" / "v2_scores.csv"
OUT = ROOT / "docs" / "results" / "face_gate_eval.csv"
GRID = [round(0.50 + 0.05 * i, 2) for i in range(10)]          # 0,50 … 0,95
MAX_RATE, MAX_UPPER = 0.02, 0.03                               # Απόφαση 17
ORIGINAL_MAX_PIXELS = 50_000_000                               # μόνο για το άνοιγμα των αρχικών εικόνων του dataset


def clopper_pearson(k: int, n: int) -> tuple[float, float]:
    """Δίπλευρο 95%, όπως το docs/results/food_gate_v2/v2_results.csv."""
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


def load_rows(base: Path, splits: tuple[str, ...]) -> list[dict]:
    with open(base / "manifest.csv", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] in splits and r["label"] in ("food", "non_food")]
    for r in rows:
        r["path"] = base / r["file"]
    return rows


def app_jpeg(path: Path) -> bytes:
    Image.MAX_IMAGE_PIXELS = ORIGINAL_MAX_PIXELS
    with Image.open(path) as img:
        im = ImageOps.exif_transpose(img).convert("RGB")
    w, h = im.size
    m = min(w, h)
    left, top = (w - m) // 2, (h - m) // 2
    sq = im.crop((left, top, left + m, top + m)).resize((min(448, m),) * 2, Image.BILINEAR)
    out = io.BytesIO()
    sq.save(out, format="JPEG", quality=85)
    return out.getvalue()


def rate_row(section, dataset, label, source, threshold, k, n, note=""):
    lo, hi = clopper_pearson(k, n)
    return {"section": section, "dataset": dataset, "label": label, "source": source,
            "threshold": "" if threshold is None else f"{threshold:.2f}", "n": n, "rejected": k,
            "rate": f"{k / n:.4f}", "ci95_lo": f"{lo:.4f}", "ci95_hi": f"{hi:.4f}", "note": note}


def main() -> int:
    if not (V1.is_dir() and V2.is_dir()):
        print(f"missing {V1} or {V2}", file=sys.stderr)
        return 1
    d = {name: f.default for name, f in Settings.model_fields.items()}      # προεπιλογές του κώδικα (pins)
    face = YuNetFaceGate(d["FACE_GATE_DIR"], revision=d["FACE_REVISION"], sha256=d["FACE_MODEL_SHA256"],
                         threshold=d["FACE_THRESHOLD"])
    prep = PhotoPipeline(None, None, None, d["MAX_PHOTO_BYTES"], d["PHOTO_MAX_EDGE_PX"])
    app_max_pixels = d["PHOTO_MAX_EDGE_PX"] ** 2                          # όπως το build_photo_pipeline

    def prepared(path: Path) -> bytes:
        raw = app_jpeg(path)
        Image.MAX_IMAGE_PIXELS = app_max_pixels
        return prep.prepare(raw)

    v1, v2 = load_rows(V1, V1_SPLITS), load_rows(V2, V2_SPLITS)
    t0, exif_rotated = time.perf_counter(), 0
    for r in [*v1, *v2]:
        Image.MAX_IMAGE_PIXELS = ORIGINAL_MAX_PIXELS
        with Image.open(r["path"]) as img:
            exif_rotated += img.getexif().get(0x0112, 1) not in (1, None)
        r["jpeg"] = prepared(r["path"])
        r["face_max"] = face.score(_open_rgb(r["jpeg"]))
    print(f"face scores: {len(v1) + len(v2)} images in {time.perf_counter() - t0:.0f} s "
          f"(EXIF orientation != 1: {exif_rotated})")

    rows_out = []
    # ---- επιλογή: μόνο food του v1
    v1_food = [r for r in v1 if r["label"] == "food"]
    chosen = None
    for t in GRID:
        k = sum(r["face_max"] >= t for r in v1_food)
        row = rate_row("v1_selection", "v1", "food", "all", t, k, len(v1_food))
        ok = k / len(v1_food) <= MAX_RATE and float(row["ci95_hi"]) <= MAX_UPPER
        row["note"] = "meets_rule" if ok else ""
        rows_out.append(row)
        if ok and chosen is None:
            chosen = t
    v1_non = [r for r in v1 if r["label"] == "non_food"]
    if chosen is None:
        print("NO threshold in the grid meets the rule: FACE_THRESHOLD stays 0.7 (Απόφαση 17). STOP.")
        _write(rows_out)
        _print_grid(rows_out)
        return 2
    rows_out[[float(r["threshold"]) for r in rows_out].index(chosen)]["note"] = "meets_rule;chosen"
    rows_out.append(rate_row("v1_report", "v1", "non_food", "all", chosen,
                             sum(r["face_max"] >= chosen for r in v1_non), len(v1_non)))

    # ---- αναφορά στο v2 με το επιλεγμένο κατώφλι
    for label in ("food", "non_food"):
        items = [r for r in v2 if r["label"] == label]
        rows_out.append(rate_row("v2_report", "v2", label, "all", chosen,
                                 sum(r["face_max"] >= chosen for r in items), len(items)))
        for source in sorted({r["source"] for r in items}):
            sub = [r for r in items if r["source"] == source]
            rows_out.append(rate_row("v2_report", "v2", label, source, chosen,
                                     sum(r["face_max"] >= chosen for r in sub), len(sub)))

    # ---- συνολικό FRR των food του v2: face Ή food gate (server, ίδια επεξεργασμένη εικόνα)
    v2_food = [r for r in v2 if r["label"] == "food"]
    food_gate = EnsembleFoodGate(d["FOOD_GATE_METADATA"], d["FOOD_GATE_ONNX_DIR"], d["SIGLIP_DIR"],
                                 metadata_sha256=d["FOOD_GATE_METADATA_SHA256"],
                                 siglip_revision=d["SIGLIP_REVISION"], siglip_sha256=d["SIGLIP_SHA256"])
    t1 = time.perf_counter()
    for r in v2_food:
        r["food_ok_app"] = food_gate.evaluate(r["jpeg"]).allowed
    print(f"food gate (server): {len(v2_food)} images in {time.perf_counter() - t1:.0f} s")
    with open(KAGGLE_SCORES, encoding="utf-8", newline="") as f:
        kaggle = {(k["source"], k["file"]): float(k["s_ens"]) for k in csv.DictReader(f)}
    kaggle_thr = food_gate.threshold
    n = len(v2_food)
    face_rej = [r["face_max"] >= chosen for r in v2_food]
    fg_app = [not r["food_ok_app"] for r in v2_food]
    fg_kaggle = [kaggle[(r["source"], Path(r["file"]).name)] < kaggle_thr for r in v2_food]
    rows_out += [
        rate_row("v2_frr", "v2", "food", "all", None, sum(fg_app), n, "food_gate_only;app_conditions"),
        rate_row("v2_frr", "v2", "food", "all", chosen, sum(a or b for a, b in zip(face_rej, fg_app)), n,
                 "face_or_food_gate;app_conditions"),
        rate_row("v2_frr", "v2", "food", "all", chosen, sum(a and not b for a, b in zip(face_rej, fg_app)), n,
                 "face_only_extra;app_conditions"),
        rate_row("v2_frr", "v2", "food", "all", None, sum(fg_kaggle), n, "food_gate_only;kaggle_v2_scores"),
        rate_row("v2_frr", "v2", "food", "all", chosen, sum(a or b for a, b in zip(face_rej, fg_kaggle)), n,
                 "face_or_food_gate;kaggle_v2_scores"),
    ]

    # ---- faces_flag (manifest, decision face_ok) στις απορρίψεις food
    for name, items in (("v1", v1_food), ("v2", v2_food)):
        flagged = [r for r in items if r["faces_flag"] not in ("0", "")]
        rows_out.append(rate_row("faces_flag", name, "food", "faces_flag>=1", chosen,
                                 sum(r["face_max"] >= chosen for r in flagged), len(flagged)))
        rows_out.append(rate_row("faces_flag", name, "food", "faces_flag=0", chosen,
                                 sum(r["face_max"] >= chosen for r in items if r not in flagged),
                                 len(items) - len(flagged)))

    _write(rows_out)
    _print_grid(rows_out)
    print(f"\nFACE_THRESHOLD (Απόφαση 17) = {chosen:.2f}")
    for row in rows_out:
        if row["section"] != "v1_selection":
            print(f"{row['section']:13} {row['dataset']} {row['label']:8} {row['source']:20} n={row['n']:4} "
                  f"rejected={row['rejected']:3} rate={row['rate']} CI95=[{row['ci95_lo']}, {row['ci95_hi']}] "
                  f"{row['note']}")
    print("\nfood with a false-positive face (file names only):")
    for name, items in (("v1", v1_food), ("v2", v2_food)):
        for r in sorted(items, key=lambda r: r["file"]):
            if r["face_max"] >= chosen:
                print(f"  {name} {r['file']}  faces_flag={r['faces_flag']}")
    all_scores = [r["face_max"] for r in v1_food]
    print(f"\nv1 food face_max: median {statistics.median(all_scores):.3f}, max {max(all_scores):.3f}")
    return 0


def _write(rows: list[dict]) -> None:
    fields = ["section", "dataset", "label", "source", "threshold", "n", "rejected", "rate", "ci95_lo", "ci95_hi",
              "note"]
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows({k: r[k] for k in fields} for r in rows)
    print(f"wrote {OUT.relative_to(ROOT)}")


def _print_grid(rows: list[dict]) -> None:
    print("\nv1 food (selection):")
    for r in rows:
        if r["section"] == "v1_selection":
            print(f"  t={r['threshold']} rejected={r['rejected']:3}/{r['n']} rate={r['rate']} "
                  f"CI95_hi={r['ci95_hi']} {r['note']}")


if __name__ == "__main__":
    sys.exit(main())
