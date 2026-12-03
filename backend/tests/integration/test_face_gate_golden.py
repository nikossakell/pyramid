"""
Golden του face gate (marker `model`): ΠΡΑΓΜΑΤΙΚΟ YuNet 2026may με τα pins των ρυθμίσεων, στις 10 golden εικόνες
(φαγητά, χωρίς πρόσωπα) μετά την επεξεργασία της εφαρμογής: κεντρικό τετράγωνο → 448 BILINEAR → JPEG 85 → prepare().
Κριτήριο: καμία ανίχνευση (face_max < FACE_THRESHOLD) σε καμία. Τυπώνει face_max και χρόνο ανά εικόνα (διάμεσος
REPEATS επαναλήψεων του evaluate(), δηλαδή decode JPEG + δύο κλίμακες + αποκωδικοποίηση).
Skip ΜΟΝΟ αν λείπει ο φάκελος των εικόνων· αν λείπει ή διαφέρει το μοντέλο, το test ΑΠΟΤΥΓΧΑΝΕΙ. pytest -m model -s.
"""
import io
import statistics
import time
from pathlib import Path

import pytest
from PIL import Image

from ai_pipeline.vision.face_gate import YuNetFaceGate
from app.services.photo_pipeline import PhotoPipeline
from tests.api.conftest import make_settings

GOLDEN = Path.home() / "datasets" / "food_gate_golden"
REPEATS = 10

pytestmark = [pytest.mark.model, pytest.mark.slow,
              pytest.mark.skipif(not GOLDEN.is_dir(), reason=f"golden images folder is missing: {GOLDEN}")]


def app_jpeg(path: Path) -> bytes:
    with Image.open(path) as img:
        im = img.convert("RGB")
    w, h = im.size
    m = min(w, h)
    left, top = (w - m) // 2, (h - m) // 2
    sq = im.crop((left, top, left + m, top + m)).resize((min(448, m),) * 2, Image.BILINEAR)
    out = io.BytesIO()
    sq.save(out, format="JPEG", quality=85)
    return out.getvalue()


def test_no_face_in_golden_after_app_processing(monkeypatch):
    s = make_settings()
    gate = YuNetFaceGate(s.FACE_GATE_DIR, revision=s.FACE_REVISION, sha256=s.FACE_MODEL_SHA256,
                         threshold=s.FACE_THRESHOLD)
    images = sorted(GOLDEN.glob("*.jpg"))
    assert len(images) == 10
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10_000_000)
    jpegs = {p.name: app_jpeg(p) for p in images}
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", s.PHOTO_MAX_EDGE_PX ** 2)     # όπως το build_photo_pipeline
    prep = PhotoPipeline(None, None, None, s.MAX_PHOTO_BYTES, s.PHOTO_MAX_EDGE_PX)
    gate.evaluate(prep.prepare(jpegs[images[0].name]))                          # προθέρμανση
    faces, times = [], []
    for name, raw in jpegs.items():
        jpeg = prep.prepare(raw)
        result = gate.evaluate(jpeg)
        runs = []
        for _ in range(REPEATS):
            t0 = time.perf_counter()
            gate.evaluate(jpeg)
            runs.append((time.perf_counter() - t0) * 1000)
        times.append(statistics.median(runs))
        print(f"\n{name}: face_max={result.scores['face_max']:.3f} allowed={result.allowed} "
              f"median={times[-1]:.1f} ms", end="")
        if not result.allowed:
            faces.append(name)
    print(f"\nmedian over images: {statistics.median(times):.1f} ms (max {max(times):.1f} ms)")
    assert faces == []
