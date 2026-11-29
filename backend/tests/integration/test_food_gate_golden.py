"""
Golden test (marker `model`): τα ΠΡΑΓΜΑΤΙΚΑ μοντέλα του server σε σύγκριση με το Kaggle (expected.json).
Skip ΜΟΝΟ αν λείπει ο φάκελος των εικόνων· αν λείπουν ή διαφέρουν τα μοντέλα, το test ΑΠΟΤΥΓΧΑΝΕΙ. Οι ανοχές δεν αλλάζουν.
Η είσοδος είναι η αρχική εικόνα, όπως στο Kaggle (όχι το prepare() των 448 px). Πίνακας: pytest -m model -s.
"""
import json
from pathlib import Path

import pytest
from PIL import Image

from ai_pipeline.vision.content_filter import EnsembleFoodGate, FalconsaiNsfwFilter
from tests.api.conftest import make_settings

GOLDEN = Path.home() / "datasets" / "food_gate_golden"
TOLERANCE = 1e-3

pytestmark = [pytest.mark.model, pytest.mark.slow,
              pytest.mark.skipif(not GOLDEN.is_dir(), reason=f"golden images folder is missing: {GOLDEN}")]


def test_golden_scores_match_kaggle(monkeypatch):
    # Το pipeline βάζει καθολικό όριο 448x448 pixels· οι golden (έως 800 px) ανοίγουν απευθείας.
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10_000_000)
    s = make_settings()
    gate = EnsembleFoodGate(s.FOOD_GATE_METADATA, s.FOOD_GATE_ONNX_DIR, s.SIGLIP_DIR,
                            metadata_sha256=s.FOOD_GATE_METADATA_SHA256,
                            siglip_revision=s.SIGLIP_REVISION, siglip_sha256=s.SIGLIP_SHA256)
    nsfw = FalconsaiNsfwFilter(s.NSFW_DIR, revision=s.NSFW_REVISION, sha256=s.NSFW_SHA256,
                               threshold=s.NSFW_THRESHOLD)
    expected = json.loads((GOLDEN / "expected.json").read_text(encoding="utf-8"))
    assert {e["file"] for e in expected} == {p.name for p in GOLDEN.glob("*.jpg")} and expected
    problems = []
    for e in expected:
        with Image.open(GOLDEN / e["file"]) as img:
            image = img.convert("RGB")
        got = gate.scores(image)
        print(f"\n{e['file']} {e['label']} p_nsfw={nsfw.score(image):.6f}")
        for k in ("s_eff", "s_sig", "s_ens"):
            delta = abs(got[k] - e[k])
            print(f"  {k}: expected={e[k]:.6f} got={got[k]:.6f} delta={delta:.2e}")
            if not delta < TOLERANCE:
                problems.append((e["file"], k, delta))
        if (got["s_ens"] >= gate.threshold) != (e["s_ens"] >= gate.threshold):
            problems.append((e["file"], "decision", got["s_ens"]))
    assert not problems, problems
