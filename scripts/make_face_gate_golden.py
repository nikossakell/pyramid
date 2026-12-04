#!/usr/bin/env python3
"""
scripts/make_face_gate_golden.py — είσοδοι και αναφορά cv2 για το golden του face gate στο onnxruntime-web
(frontend/tests/yunet.test.ts). Θέλει opencv-python (dev).

Από κάθε ~/datasets/food_gate_golden/*.jpg (φαγητά, χωρίς πρόσωπα): κεντρικό τετράγωνο → 448 BILINEAR →
face_gate.scales() (οι ΙΔΙΕΣ δύο κλίμακες με τον server). Γράφει ΕΚΤΟΣ repo, στο ~/datasets/face_gate_golden/:
  - <όνομα>_<W>x<H>.rgb: τα pixels RGB uint8 χωρίς επικεφαλίδα, ώστε ο browser-κώδικας να πάρει ακριβώς την ίδια είσοδο·
  - expected.json: sha256 κάθε .rgb και, ανά κατώφλι (0,1 / 0,3 / 0,7), τα scores του cv2.FaceDetectorYN· και, για
    κάθε τετράγωνο 448, το face_max του server (YuNetFaceGate.score: δύο κλίμακες με Pillow), για τη ροή του browser
    (canvas → δύο κλίμακες → onnxruntime-web). Μόνο scores· καμία συντεταγμένη.

    ./venv/bin/python scripts/make_face_gate_golden.py
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from ai_pipeline.vision import face_gate, yunet  # noqa: E402
from ai_pipeline.vision.face_gate import YuNetFaceGate  # noqa: E402
from app.config import Settings  # noqa: E402

GOLDEN = Path.home() / "datasets" / "food_gate_golden"
OUT = Path.home() / "datasets" / "face_gate_golden"
THRESHOLDS = (0.1, 0.3, 0.7)


def square_448(path: Path) -> Image.Image:
    with Image.open(path) as img:
        im = img.convert("RGB")
    w, h = im.size
    m = min(w, h)
    left, top = (w - m) // 2, (h - m) // 2
    return im.crop((left, top, left + m, top + m)).resize((448, 448), Image.BILINEAR)


def main() -> int:
    images = sorted(GOLDEN.glob("*.jpg"))
    if not images:
        print(f"no golden images in {GOLDEN}", file=sys.stderr)
        return 1
    d = {name: f.default for name, f in Settings.model_fields.items()}      # προεπιλογές του κώδικα (pins)
    model = d["FACE_GATE_DIR"] / face_gate.MODEL_FILE
    if hashlib.sha256(model.read_bytes()).hexdigest() != d["FACE_MODEL_SHA256"]:
        print("face model sha256 does not match FACE_MODEL_SHA256", file=sys.stderr)
        return 1
    gate = YuNetFaceGate(d["FACE_GATE_DIR"], revision=d["FACE_REVISION"], sha256=d["FACE_MODEL_SHA256"],
                         threshold=d["FACE_THRESHOLD"])
    Image.MAX_IMAGE_PIXELS = 10_000_000
    OUT.mkdir(exist_ok=True)
    expected = {"model_sha256": d["FACE_MODEL_SHA256"], "nms_threshold": yunet.NMS_THRESHOLD, "top_k": yunet.TOP_K,
                "opencv": cv2.__version__, "threshold": d["FACE_THRESHOLD"], "items": []}
    for path in images:
        square = square_448(path)
        for rgb in face_gate.scales(square):
            h, w = rgb.shape[:2]
            name = f"{path.stem}_{w}x{h}.rgb"
            raw = np.ascontiguousarray(rgb).tobytes()
            (OUT / name).write_bytes(raw)
            item = {"file": name, "width": w, "height": h, "sha256": hashlib.sha256(raw).hexdigest(), "scores": {}}
            if (w, h) == square.size:
                item["face_max"] = gate.score(square)            # ο server, όλες οι κλίμακες
            for thr in THRESHOLDS:
                det = cv2.FaceDetectorYN.create(str(model), "", (w, h), thr, yunet.NMS_THRESHOLD, yunet.TOP_K)
                _, faces = det.detect(np.ascontiguousarray(rgb[:, :, ::-1]))
                item["scores"][str(thr)] = [] if faces is None else [float(f[14]) for f in faces]
            expected["items"].append(item)
    (OUT / "expected.json").write_text(json.dumps(expected, indent=1), encoding="utf-8")
    print(f"{len(expected['items'])} inputs -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
