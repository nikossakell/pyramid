"""
ai_pipeline/vision/yunet.py — είσοδος και αποκωδικοποίηση του YuNet (face gate). Καθαρό numpy, χωρίς onnxruntime.

Προδιαγραφή: docs/face_gate_decode.md (ίδια με το frontend/src/ml/yunet.ts· κοινά tests στο
tests/fixtures/yunet_decode_cases.json). Τα σημεία προσώπου (kps_*) δεν διαβάζονται. Κάθε ασυνέπεια στις εξόδους
σηκώνει ValueError (fail-closed), ποτέ «καμία ανίχνευση».
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

STRIDES = (8, 16, 32)
DIVISOR = 32                                      # συμπλήρωση όπως το OpenCV (padWithDivisor)
MAX_SIDE = 640                                    # όριο λογικής εισόδου (όχι κατώφλι)· η εφαρμογή στέλνει ≤ 448
INPUT_NAME = "input"
OUTPUT_NAMES = tuple(f"{kind}_{s}" for kind in ("cls", "obj", "bbox") for s in STRIDES)
NMS_THRESHOLD = 0.3                               # προεπιλογή του cv2.FaceDetectorYN.create
TOP_K = 5000                                      # προεπιλογή του cv2.FaceDetectorYN.create

_F32 = np.float32


@dataclass(frozen=True)
class Face:
    """Κουτί στο σύστημα της εισόδου (padW×padH) και score. Μένει στη μνήμη· ποτέ σε audit ή log."""
    x: float
    y: float
    w: float
    h: float
    score: float


def pad_size(n: int) -> int:
    """Επόμενο πολλαπλάσιο του 32 (OpenCV: ((n - 1) / 32 + 1) * 32)."""
    return ((n - 1) // DIVISOR + 1) * DIVISOR


def make_input(rgb: np.ndarray, max_side: int = MAX_SIDE) -> np.ndarray:
    """RGB uint8 H×W×3 (1 ≤ H, W ≤ max_side) → [1, 3, pad(H), pad(W)] float32 BGR 0…255, μηδενικά δεξιά/κάτω.
    padW/padH της αποκωδικοποίησης = shape[3]/shape[2]."""
    if not isinstance(rgb, np.ndarray) or rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("yunet_input_format")
    h, w = rgb.shape[:2]
    if not (0 < h <= max_side and 0 < w <= max_side):
        raise ValueError("yunet_input_size")
    x = np.zeros((1, 3, pad_size(h), pad_size(w)), dtype=_F32)
    x[0, :, :h, :w] = rgb[:, :, ::-1].transpose(2, 0, 1)
    return x


def _per_stride(outputs: Mapping[str, np.ndarray], pad_w: int, pad_h: int):
    if not (pad_w > 0 and pad_h > 0 and pad_w % DIVISOR == 0 and pad_h % DIVISOR == 0):
        raise ValueError("yunet_pad_size")
    result = []
    for s in STRIDES:
        cols, n = pad_w // s, (pad_w // s) * (pad_h // s)
        try:
            cls, obj, bbox = (np.asarray(outputs[f"{k}_{s}"], dtype=_F32).reshape(-1) for k in ("cls", "obj", "bbox"))
        except KeyError:
            raise ValueError("yunet_output_missing") from None
        if cls.size != n or obj.size != n or bbox.size != 4 * n:
            raise ValueError("yunet_output_shape")
        if not (np.isfinite(cls).all() and np.isfinite(obj).all() and np.isfinite(bbox).all()):
            raise ValueError("yunet_output_not_finite")
        score = np.sqrt(np.clip(cls, 0, 1) * np.clip(obj, 0, 1))
        result.append((s, cols, score, bbox.reshape(n, 4)))
    return result


def max_score(outputs: Mapping[str, np.ndarray], pad_w: int, pad_h: int) -> float:
    """Μέγιστο score σε όλα τα priors (spec §6)."""
    return float(max((float(score.max()) for _, _, score, _ in _per_stride(outputs, pad_w, pad_h) if score.size),
                     default=0.0))


def decode(outputs: Mapping[str, np.ndarray], score_threshold: float, pad_w: int, pad_h: int,
           nms_threshold: float = NMS_THRESHOLD, top_k: int = TOP_K) -> list[Face]:
    """Αποκωδικοποίηση και NMS όπως το cv2.FaceDetectorYN (spec §3–§5). Φθίνον score."""
    thr = _F32(score_threshold)
    faces: list[Face] = []
    for s, cols, score, bbox in _per_stride(outputs, pad_w, pad_h):
        idx = np.nonzero(~(score < thr))[0]
        if not idx.size:
            continue
        b, stride = bbox[idx], _F32(s)
        r, c = (idx // cols).astype(_F32), (idx % cols).astype(_F32)
        with np.errstate(over="ignore"):
            w, h = np.exp(b[:, 2]) * stride, np.exp(b[:, 3]) * stride
        if not (np.isfinite(w).all() and np.isfinite(h).all()):
            raise ValueError("yunet_box_not_finite")
        x = (c + b[:, 0]) * stride - w / _F32(2)
        y = (r + b[:, 1]) * stride - h / _F32(2)
        faces += [Face(*map(float, v)) for v in zip(x, y, w, h, score[idx], strict=True)]
    return _nms(faces, thr, _F32(nms_threshold), top_k)


def _overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> np.float32:
    area_a, area_b = a[2] * a[3], b[2] * b[3]
    if area_a + area_b <= 0:
        return _F32(1)
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    inter = (x2 - x1) * (y2 - y1) if x2 > x1 and y2 > y1 else 0
    return _F32(1) - _F32(1.0 - inter / (area_a + area_b - inter))


def _nms(faces: list[Face], thr: np.float32, nms_thr: np.float32, top_k: int) -> list[Face]:
    if len(faces) <= 1:
        return faces
    rects = [(math.trunc(f.x), math.trunc(f.y), math.trunc(f.w), math.trunc(f.h)) for f in faces]
    order = sorted((i for i, f in enumerate(faces) if _F32(f.score) > thr), key=lambda i: -faces[i].score)
    if top_k > 0:
        order = order[:top_k]
    kept: list[int] = []
    for i in order:
        if all(_overlap(rects[i], rects[k]) <= nms_thr for k in kept):
            kept.append(i)
    return [faces[i] for i in kept]
