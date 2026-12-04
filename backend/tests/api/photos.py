"""Συνθετικές εικόνες για τα tests της φωτογραφίας (δημιουργούνται στη RAM, ποτέ σε δίσκο)."""
import io

from PIL import Image


def jpeg(width=400, height=300, color=(180, 120, 60), quality=85) -> bytes:
    img = Image.new("RGB", (width, height), color)
    for x in range(0, width, 40):                 # λίγη υφή, όχι μονόχρωμο
        img.paste((60, 160, 60), (x, 0, min(x + 20, width), height // 2))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=quality)
    return out.getvalue()


def dark_jpeg() -> bytes:
    """Σχεδόν μαύρη: το demo food gate (μέση φωτεινότητα < 10) την απορρίπτει."""
    return _solid((0, 0, 0))


def _solid(color, size=(320, 240)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format="JPEG")
    return out.getvalue()


def png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (100, 100), (200, 100, 50)).save(out, format="PNG")
    return out.getvalue()


def bomb_jpeg() -> bytes:
    """Μικρό έγκυρο JPEG του οποίου η κεφαλίδα (SOF0) δηλώνει 60000 x 60000: decompression bomb."""
    data = bytearray(_solid((120, 120, 120), (16, 16)))
    sof = data.index(b"\xff\xc0")
    data[sof + 5:sof + 9] = (60000).to_bytes(2, "big") * 2
    return bytes(data)


# ---------------------------------------------------------------- face gate (YuNet) χωρίς μοντέλο

FACE_REV = "f" * 40
FACE_MODEL_BYTES = b"yunet"


def face_model_dir(path):
    """Φάκελος όπως ο models/face_gate/ με ψεύτικο .onnx (sha256 του FACE_MODEL_BYTES) και REVISION.txt."""
    from ai_pipeline.vision.face_gate import MODEL_FILE
    path.mkdir()
    (path / MODEL_FILE).write_bytes(FACE_MODEL_BYTES)
    (path / "REVISION.txt").write_text(FACE_REV + "\n", encoding="utf-8")
    return path


def yunet_outputs(x, score: float) -> dict:
    """Έξοδοι YuNet για την είσοδο x ([1,3,H,W]) με ένα prior score = sqrt(score·score) στο stride 32, όλα τα άλλα 0."""
    import numpy as np
    pad_h, pad_w = x.shape[2], x.shape[3]
    out = {}
    for s in (8, 16, 32):
        n = (pad_w // s) * (pad_h // s)
        out[f"cls_{s}"] = np.zeros((1, n, 1), np.float32)
        out[f"obj_{s}"] = np.zeros((1, n, 1), np.float32)
        out[f"bbox_{s}"] = np.zeros((1, n, 4), np.float32)
    out["cls_32"][0, 0, 0] = out["obj_32"][0, 0, 0] = score
    return out


def fake_face_gate(path, score=0.0, *, threshold=0.75, seen=None, **kw):
    """YuNetFaceGate με ψεύτικο loader. score: αριθμός ή συνάρτηση της εισόδου x. seen: λίστα με τα σχήματα εισόδου.
    Προεπιλογή threshold = FACE_THRESHOLD (0,75, Στάδιο Δ, Αποφάσεις 17–19)."""
    from ai_pipeline.vision.face_gate import YuNetFaceGate
    import hashlib

    def loader(onnx_path):
        def run(x):
            if seen is not None:
                seen.append(tuple(x.shape))
            return yunet_outputs(x, score(x) if callable(score) else score)
        return run
    return YuNetFaceGate(path, **{"revision": FACE_REV, "sha256": hashlib.sha256(FACE_MODEL_BYTES).hexdigest(),
                                  "threshold": threshold, "loader": loader, **kw})
