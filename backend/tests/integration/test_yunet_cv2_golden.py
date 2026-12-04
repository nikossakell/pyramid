"""
Ισοδυναμία (marker `model`): onnxruntime + yunet.py έναντι cv2.FaceDetectorYN, με το face_detection_yunet_2026may.onnx,
στις 10 golden εικόνες του food gate (χωρίς πρόσωπα). Είσοδος: κεντρικό τετράγωνο → 448 BILINEAR → face_gate.scales()
(οι ΙΔΙΕΣ δύο κλίμακες με τον server: 448 και 160). Και τα δύο τρέχουν στο εγγενές μέγεθος (το cv2 με setInputSize,
το onnxruntime με δυναμική είσοδο). Κριτήριο: ίδιος αριθμός ανιχνεύσεων και |Δscore| < 1e-3 σε κάθε κατώφλι
(0,1 / 0,3 / 0,7), και καμία ανίχνευση στο 0,7. Το ίδιο ελέγχεται για το onnxruntime-web στο
frontend/tests/yunet.test.ts με το ~/datasets/face_gate_golden/ (scripts/make_face_gate_golden.py).
Skip αν λείπει ο φάκελος των golden ή το opencv-python (dev). Αν λείπει ή διαφέρει το μοντέλο, το test ΑΠΟΤΥΓΧΑΝΕΙ.
Πίνακας: pytest -m model -s.
"""
import hashlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from ai_pipeline.vision import face_gate, yunet
from tests.api.conftest import make_settings

cv2 = pytest.importorskip("cv2", reason="opencv-python (dev) is not installed")

GOLDEN = Path.home() / "datasets" / "food_gate_golden"
# Κατώφλια ελέγχου της ισοδυναμίας (όχι το κατώφλι της εφαρμογής). Τα χαμηλά δίνουν ανιχνεύσεις. Το 0,7 ήταν το παλιό
# προσωρινό κατώφλι· το ισχύον FACE_THRESHOLD είναι 0,75 (Στάδιο Δ, Αποφάσεις 17–19). Καμία ανίχνευση στο 0,7 ⇒ καμία
# και στο 0,75.
THRESHOLDS = (0.1, 0.3, 0.7)
SCORE_TOL = 1e-3
BOX_TOL = 1e-2                                    # pixels

pytestmark = [pytest.mark.model,
              pytest.mark.skipif(not GOLDEN.is_dir(), reason=f"golden images folder is missing: {GOLDEN}")]


def square_448(path: Path) -> Image.Image:
    with Image.open(path) as img:
        im = img.convert("RGB")
    w, h = im.size
    m = min(w, h)
    left, top = (w - m) // 2, (h - m) // 2
    return im.crop((left, top, left + m, top + m)).resize((448, 448), Image.BILINEAR)


def cv2_faces(model: Path, rgb: np.ndarray, threshold: float) -> list[list[float]]:
    h, w = rgb.shape[:2]
    det = cv2.FaceDetectorYN.create(str(model), "", (w, h), threshold, yunet.NMS_THRESHOLD, yunet.TOP_K)
    _, faces = det.detect(np.ascontiguousarray(rgb[:, :, ::-1]))
    return [] if faces is None else faces.tolist()


def test_decode_matches_cv2_face_detector_yn(monkeypatch):
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10_000_000)
    s = make_settings()
    model = s.FACE_GATE_DIR / face_gate.MODEL_FILE
    assert hashlib.sha256(model.read_bytes()).hexdigest() == s.FACE_MODEL_SHA256
    run = face_gate.load_yunet(model)                                     # ο ΙΔΙΟΣ loader με τον server
    images = sorted(GOLDEN.glob("*.jpg"))
    assert len(images) == 10
    problems, worst, totals = [], 0.0, dict.fromkeys(THRESHOLDS, 0)
    for path in images:
        for rgb in face_gate.scales(square_448(path)):
            x = yunet.make_input(rgb)
            pad_w, pad_h = x.shape[3], x.shape[2]
            outputs = run(x)
            line = [f"{path.name} {rgb.shape[1]}: max={yunet.max_score(outputs, pad_w, pad_h):.4f}"]
            for thr in THRESHOLDS:
                ours = yunet.decode(outputs, thr, pad_w, pad_h)
                theirs = cv2_faces(model, rgb, thr)
                totals[thr] += len(ours)
                line.append(f"n@{thr}={len(ours)}/{len(theirs)}")
                if len(ours) != len(theirs):
                    problems.append((path.name, rgb.shape, thr, "count", len(ours), len(theirs)))
                    continue
                for a, b in zip(ours, theirs, strict=True):
                    d_score = abs(a.score - b[14])
                    d_box = max(abs(a.x - b[0]), abs(a.y - b[1]), abs(a.w - b[2]), abs(a.h - b[3]))
                    worst = max(worst, d_score)
                    if not (d_score < SCORE_TOL and d_box < BOX_TOL):
                        problems.append((path.name, rgb.shape, thr, d_score, d_box))
                if thr == 0.7 and ours:
                    problems.append((path.name, rgb.shape, "face_at_0.7", len(ours)))
            print("\n" + " ".join(line), end="")
    print(f"\ntotals {totals}  max |Δscore| = {worst:.2e}")
    assert not problems, problems
