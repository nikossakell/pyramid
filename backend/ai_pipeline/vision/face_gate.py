"""
ai_pipeline/vision/face_gate.py — face gate (YuNet 2026may, onnxruntime, CPU). Απορρίπτει κάθε φωτογραφία με πρόσωπο
(πολιτική Α, ΠΡΟΣΧΕΔΙΟ· docs/decisions/2026-12-01_face_gate.txt).

Σειρά στο pipeline: prepare() → NSFW → FACE → food gate → αναγνώριση. Δύο κλίμακες, γιατί ο YuNet πιάνει πρόσωπα
~10–300 px: η εικόνα όπως έρχεται (≤ 448) και σμίκρυνση ώστε η μεγαλύτερη πλευρά να είναι SMALL_SIDE (ένα πρόσωπο που
γεμίζει το καρέ γίνεται ~160 px). Πρόσωπο = μέγιστο score σε όλα τα priors και των δύο κλιμάκων ≥ κατώφλι.
Αποκωδικοποίηση: yunet.py (docs/face_gate_decode.md). Όλα στη RAM. Στο audit πηγαίνει ΜΟΝΟ το μέγιστο score
(face_max)· ποτέ συντεταγμένες, ποτέ πλήθος προσώπων. Κάθε πρόβλημα στη φόρτωση σηκώνει FilterLoadError (503)· κάθε
πρόβλημα στο αίτημα σηκώνει exception (το pipeline απορρίπτει).
"""
import os
import threading
from pathlib import Path
from typing import Callable, Mapping

import numpy as np
from PIL import Image

from ai_pipeline.vision import yunet
from ai_pipeline.vision.content_filter import (SCORE_DECIMALS, FilterLoadError, _open_rgb, _probability,
                                               verify_sha256)
from ai_pipeline.vision.face_gate_params import PARAMS
from ai_pipeline.vision.olivegemma import REVISION_FILE
from ai_pipeline.vision.types import FilterResult

os.environ["ORT_DISABLE_TELEMETRY"] = "1"         # πριν από κάθε import του onnxruntime (Απόφαση 18 του food gate)

MODEL_FILE: str = PARAMS["model_file"]             # κοινά με τον browser: face_gate_params.json
SMALL_SIDE: int = PARAMS["small_side"]             # ΠΡΟΣΧΕΔΙΟ (R7): δεύτερη κλίμακα, μεγαλύτερη πλευρά σε pixels
SCORE_KEY = "face_max"
RunFn = Callable[[np.ndarray], Mapping[str, np.ndarray]]


def scales(image: Image.Image) -> list[np.ndarray]:
    """Οι δύο κλίμακες ως RGB uint8: η εικόνα όπως είναι, και BILINEAR με μεγαλύτερη πλευρά SMALL_SIDE (μόνο αν η
    εικόνα είναι μεγαλύτερη· ποτέ μεγέθυνση). ΙΔΙΑ συνάρτηση για εφαρμογή, tests και scripts/eval_face_gate.py."""
    rgb = image.convert("RGB")
    out = [np.asarray(rgb)]
    w, h = rgb.size
    longest = max(w, h)
    if longest > SMALL_SIDE:
        size = (max(1, round(w * SMALL_SIDE / longest)), max(1, round(h * SMALL_SIDE / longest)))
        out.append(np.asarray(rgb.resize(size, Image.BILINEAR)))
    return out


def load_yunet(onnx_path: Path) -> RunFn:
    import onnxruntime as ort
    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    if [i.name for i in session.get_inputs()] != [yunet.INPUT_NAME] or \
            not set(yunet.OUTPUT_NAMES) <= {o.name for o in session.get_outputs()}:
        raise FilterLoadError("face_model_io_mismatch")

    def run(x: np.ndarray) -> Mapping[str, np.ndarray]:
        return dict(zip(yunet.OUTPUT_NAMES, session.run(list(yunet.OUTPUT_NAMES), {yunet.INPUT_NAME: x}), strict=True))
    return run


class YuNetFaceGate:
    name, is_demo = "yunet_face_gate", False

    def __init__(self, model_dir: Path, *, revision: str, sha256: str, threshold: float,
                 loader: Callable[[Path], RunFn] = load_yunet):
        try:
            found = (model_dir / REVISION_FILE).read_text(encoding="utf-8").strip()
        except OSError:
            raise FilterLoadError("revision_missing") from None
        if found != revision:
            raise FilterLoadError("revision_mismatch")
        verify_sha256(model_dir / MODEL_FILE, sha256)
        self.threshold = _probability(threshold)
        self.version = f"yunet-2026may@{revision}"
        self._run = loader(model_dir / MODEL_FILE)
        self._lock = threading.Lock()             # ένα inference τη φορά, όπως τα άλλα φίλτρα

    def score(self, image: Image.Image) -> float:
        """Μέγιστο score προσώπου στις δύο κλίμακες (0…1)."""
        best = 0.0
        with self._lock:
            for rgb in scales(image):
                x = yunet.make_input(rgb)
                best = max(best, yunet.max_score(self._run(x), x.shape[3], x.shape[2]))
        return _probability(best)

    def evaluate(self, jpeg: bytes) -> FilterResult:
        s = self.score(_open_rgb(jpeg))
        return FilterResult(s < self.threshold, {SCORE_KEY: round(s, SCORE_DECIMALS)})

    def allows(self, jpeg: bytes) -> bool:
        return self.evaluate(jpeg).allowed
