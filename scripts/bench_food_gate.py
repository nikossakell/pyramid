#!/usr/bin/env python3
"""
scripts/bench_food_gate.py — χρόνος ανά εικόνα σε CPU (NSFW, EfficientNet, SigLIP, σύνολο): median από 10 επαναλήψεις
ανά golden εικόνα, μετά από μία εκτέλεση προθέρμανσης. Μετρά και την προεπεξεργασία, όχι τη φόρτωση ή το decode.
Γράφει ΜΟΝΟ χρόνους (καμία εικόνα, κανένα σκορ) στο docs/results/food_gate_timing.csv.

    ./venv/bin/python scripts/bench_food_gate.py
"""
import csv
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image  # noqa: E402

from ai_pipeline.vision.content_filter import EnsembleFoodGate, FalconsaiNsfwFilter  # noqa: E402
from app.config import Settings  # noqa: E402

GOLDEN = Path.home() / "datasets" / "food_gate_golden"
OUT = ROOT / "docs" / "results" / "food_gate_timing.csv"
REPEATS = 10
STAGES = ("nsfw", "efficientnet", "siglip")


def main() -> int:
    images = sorted(GOLDEN.glob("*.jpg"))
    if not images:
        print(f"no golden images in {GOLDEN}", file=sys.stderr)
        return 1
    d = {name: f.default for name, f in Settings.model_fields.items()}      # προεπιλογές του κώδικα, χωρίς μυστικά
    nsfw = FalconsaiNsfwFilter(d["NSFW_DIR"], revision=d["NSFW_REVISION"], sha256=d["NSFW_SHA256"],
                               threshold=d["NSFW_THRESHOLD"])
    gate = EnsembleFoodGate(d["FOOD_GATE_METADATA"], d["FOOD_GATE_ONNX_DIR"], d["SIGLIP_DIR"],
                            metadata_sha256=d["FOOD_GATE_METADATA_SHA256"],
                            siglip_revision=d["SIGLIP_REVISION"], siglip_sha256=d["SIGLIP_SHA256"])
    runners = dict(zip(STAGES, (nsfw.score, gate._eff, gate._sig)))
    rows = []
    for path in images:
        with Image.open(path) as img:
            image = img.convert("RGB")
        for run in runners.values():
            run(image)
        times = {stage: [] for stage in (*STAGES, "total")}
        for _ in range(REPEATS):
            total = 0.0
            for stage, run in runners.items():
                t0 = time.perf_counter()
                run(image)
                ms = (time.perf_counter() - t0) * 1000
                times[stage].append(ms)
                total += ms
            times["total"].append(total)
        rows.append([path.name, REPEATS, *(round(statistics.median(v), 1) for v in times.values())])
    rows.append(["median_of_images", REPEATS,
                 *(round(statistics.median(r[i] for r in rows), 1) for i in range(2, 6))])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["image", "repeats", "nsfw_ms", "efficientnet_ms", "siglip_ms", "total_ms"])
        writer.writerows(rows)
    print(OUT.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
