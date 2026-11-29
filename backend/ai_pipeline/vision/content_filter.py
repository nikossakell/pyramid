"""
ai_pipeline/vision/content_filter.py — φίλτρο NSFW (Falconsai) και food gate #2 (EfficientNet-B0 + SigLIP), σε CPU.

Κατώφλι food gate, φράσεις, σειρά φράσεων και προεπεξεργασία διαβάζονται ΜΟΝΟ από το food_gate_metadata.json
(παγωμένα· docs/decisions/2026-11-28_food_gate_integration.txt). float32, καμία κβάντιση. Τοπικά αρχεία, εκτός
σύνδεσης. Οι εικόνες μένουν στη RAM (R4). Κάθε πρόβλημα στη φόρτωση σηκώνει exception (η εφαρμογή δίνει 503)· κάθε
πρόβλημα στο αίτημα επίσης (το pipeline απορρίπτει). Μη πεπερασμένο σκορ = σφάλμα, ποτέ πέρασμα.
"""
import hashlib
import io
import json
import math
import os
import threading
from pathlib import Path
from typing import Callable, Sequence

from PIL import Image

from ai_pipeline.vision.olivegemma import REVISION_FILE, WEIGHTS_FILE, sha256_file
from ai_pipeline.vision.types import FilterResult

# Το onnxruntime στέλνει από προεπιλογή τηλεμετρία στη Microsoft και γράφει μόνιμο αναγνωριστικό (Privacy.md του πακέτου).
# Πρέπει να κλείσει ΠΡΙΝ από κάθε import του (το disable_telemetry_events() είναι αργά). Και στο app/__init__.py.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"

SCORE_DECIMALS = 3                                # μόνο για το audit· η απόφαση παίρνεται με την ακριβή τιμή
ScoreFn = Callable[[Image.Image], float]


class FilterLoadError(RuntimeError):
    """Το μήνυμα είναι σταθερός κωδικός (χωρίς paths), ώστε να μπαίνει στο log."""


def verify_sha256(path: Path, expected: str) -> None:
    if not path.is_file():
        raise FilterLoadError("file_missing")
    if sha256_file(path) != expected:
        raise FilterLoadError("sha256_mismatch")


def verify_snapshot(model_dir: Path, revision: str, sha256: str) -> None:
    try:
        found = (model_dir / REVISION_FILE).read_text(encoding="utf-8").strip()
    except OSError:
        raise FilterLoadError("revision_missing") from None
    if found != revision:
        raise FilterLoadError("revision_mismatch")
    verify_sha256(model_dir / WEIGHTS_FILE, sha256)


def load_metadata(path: Path, sha256: str) -> dict:
    """Ελέγχονται και διαβάζονται τα ΙΔΙΑ bytes (μία ανάγνωση)."""
    try:
        raw = path.read_bytes()
    except OSError:
        raise FilterLoadError("metadata_missing") from None
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise FilterLoadError("metadata_sha256_mismatch")
    return json.loads(raw)


def check_transforms(transforms, preprocess: dict) -> None:
    """Τα transforms του torchvision πρέπει να είναι ακριβώς αυτά του metadata (όχι assert: χάνεται με python -O)."""
    actual = (list(transforms.resize_size), list(transforms.crop_size), transforms.interpolation.value,
              list(transforms.mean), list(transforms.std), transforms.antialias)
    expected = ([preprocess["resize_shorter_side"]], [preprocess["center_crop"]], preprocess["interpolation"],
                preprocess["mean"], preprocess["std"], True)
    if actual != expected:
        raise FilterLoadError("preprocess_mismatch")


def _offline() -> None:
    for var in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY"):
        os.environ[var] = "1"


def _probability(value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or not -1e-6 <= value <= 1 + 1e-6:      # NaN >= κατώφλι είναι False: θα περνούσε το NSFW
        raise ValueError("invalid_score")
    return value


def _open_rgb(jpeg: bytes) -> Image.Image:
    with Image.open(io.BytesIO(jpeg)) as img:
        return img.convert("RGB")


# ------------------------------------------------------------------ φόρτωση μοντέλων

def load_nsfw(model_dir: Path) -> ScoreFn:
    _offline()
    import torch
    from transformers import AutoImageProcessor, ViTForImageClassification
    processor = AutoImageProcessor.from_pretrained(str(model_dir), local_files_only=True, trust_remote_code=False)
    model = ViTForImageClassification.from_pretrained(
        str(model_dir), dtype=torch.float32, local_files_only=True, trust_remote_code=False,
        use_safetensors=True).to("cpu").eval()
    index = [int(i) for i, label in model.config.id2label.items() if label == "nsfw"]
    if len(index) != 1:
        raise FilterLoadError("nsfw_label_missing")

    def score(image: Image.Image) -> float:
        with torch.inference_mode():
            logits = model(**processor(images=image, return_tensors="pt")).logits
            return logits.softmax(dim=-1)[0, index[0]].item()
    return score


def load_efficientnet(onnx_path: Path, preprocess: dict, food_index: int) -> ScoreFn:
    import onnxruntime as ort
    from torchvision.models import EfficientNet_B0_Weights
    transforms = EfficientNet_B0_Weights.IMAGENET1K_V1.transforms()     # μόνο ορισμός transforms, χωρίς download βαρών
    check_transforms(transforms, preprocess)
    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])

    def score(image: Image.Image) -> float:
        probs = session.run(["probs"], {"input": transforms(image).unsqueeze(0).numpy()})[0]
        return float(probs[0, food_index])                              # το softmax είναι ήδη μέσα στο μοντέλο
    return score


def load_siglip(model_dir: Path, positive: Sequence[str], negative: Sequence[str]) -> ScoreFn:
    _offline()
    import torch
    from transformers import AutoProcessor, SiglipModel
    if not positive or not negative:
        raise FilterLoadError("prompts_missing")
    processor = AutoProcessor.from_pretrained(str(model_dir), local_files_only=True, trust_remote_code=False)
    if type(processor.image_processor).__name__ != "SiglipImageProcessor":   # όχι ...Pil: άλλο resize από το Kaggle
        raise FilterLoadError("siglip_processor_mismatch")
    model = SiglipModel.from_pretrained(
        str(model_dir), dtype=torch.float32, local_files_only=True, trust_remote_code=False,
        use_safetensors=True).to("cpu").eval()

    def normalized(features):                                           # transformers 5: BaseModelOutputWithPooling
        pooled = features.pooler_output
        return pooled / pooled.norm(p=2, dim=-1, keepdim=True)

    with torch.inference_mode():
        tokens = processor(text=[*positive, *negative], padding="max_length", return_tensors="pt")
        text = normalized(model.get_text_features(**tokens))            # μία φορά, στην εκκίνηση

    def score(image: Image.Image) -> float:
        with torch.inference_mode():
            pixels = processor(images=image, return_tensors="pt")
            logits = normalized(model.get_image_features(**pixels)) @ text.T * model.logit_scale.exp() + model.logit_bias
            return logits.softmax(dim=-1)[0, :len(positive)].sum().item()
    return score


# ------------------------------------------------------------------ φίλτρα

class FalconsaiNsfwFilter:
    name, is_demo = "falconsai_nsfw", False

    def __init__(self, model_dir: Path, *, revision: str, sha256: str, threshold: float,
                 loader: Callable[[Path], ScoreFn] = load_nsfw):
        verify_snapshot(model_dir, revision, sha256)
        self.threshold = threshold
        self.version = f"falconsai-nsfw@{revision}"
        self._score = loader(model_dir)
        self._lock = threading.Lock()             # ένα inference τη φορά: σταθερή μνήμη με ταυτόχρονα αιτήματα

    def score(self, image: Image.Image) -> float:
        with self._lock:
            return _probability(self._score(image))

    def evaluate(self, jpeg: bytes) -> FilterResult:
        p = self.score(_open_rgb(jpeg))
        return FilterResult(p < self.threshold, {"p_nsfw": round(p, SCORE_DECIMALS)})

    def allows(self, jpeg: bytes) -> bool:
        return self.evaluate(jpeg).allowed


class EnsembleFoodGate:
    name, is_demo = "ensemble_food_gate", False

    def __init__(self, metadata_path: Path, onnx_dir: Path, siglip_dir: Path, *, metadata_sha256: str,
                 siglip_revision: str, siglip_sha256: str,
                 eff_loader: Callable[[Path, dict, int], ScoreFn] = load_efficientnet,
                 siglip_loader: Callable[[Path, Sequence[str], Sequence[str]], ScoreFn] = load_siglip):
        metadata = load_metadata(metadata_path, metadata_sha256)
        server = metadata["server"]
        onnx_path = onnx_dir / server["file"]
        verify_sha256(onnx_path, server["sha256"])
        verify_snapshot(siglip_dir, siglip_revision, siglip_sha256)
        self.threshold = _probability(server["threshold"])
        self.version = f"efficientnet-b0@{server['sha256'][:12]}+siglip@{siglip_revision}"
        self._eff = eff_loader(onnx_path, server["preprocess"], metadata["food_index"])
        self._sig = siglip_loader(siglip_dir, server["siglip_prompts_positive"], server["siglip_prompts_negative"])
        self._lock = threading.Lock()

    def scores(self, image: Image.Image) -> dict[str, float]:
        with self._lock:
            s_eff, s_sig = _probability(self._eff(image)), _probability(self._sig(image))
        return {"s_eff": s_eff, "s_sig": s_sig, "s_ens": (s_eff + s_sig) / 2}

    def evaluate(self, jpeg: bytes) -> FilterResult:
        s = self.scores(_open_rgb(jpeg))
        return FilterResult(s["s_ens"] >= self.threshold, {k: round(v, SCORE_DECIMALS) for k, v in s.items()})

    def allows(self, jpeg: bytes) -> bool:
        return self.evaluate(jpeg).allowed
