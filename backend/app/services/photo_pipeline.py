"""
app/services/photo_pipeline.py — φωτογραφία γεύματος: ΜΟΝΟ στη RAM, ποτέ σε δίσκο, βάση ή log (R4, Κανόνες 7-8).

Σειρά (κάθε βήμα απορρίπτει με PhotoRejected· fail-closed σε κάθε σφάλμα):
    πρόσβαση (JWT, ομάδα ελέγχου, αναστολή)          — στο api/meals.py, πριν διαβαστεί το σώμα
    μορφή: Content-Type image/jpeg, ≤ MAX_PHOTO_BYTES, υπογραφή FF D8 FF, Pillow (MAX_IMAGE_PIXELS, μεγαλύτερη
           πλευρά ≤ PHOTO_MAX_EDGE_PX ελεγμένη ΠΡΙΝ την αποσυμπίεση), νέα κωδικοποίηση JPEG στη RAM (χωρίς EXIF)
    NSFW (ContentFilter) -> πρόσωπο (ContentFilter, face gate) -> food / non-food #2 (ContentFilter)
    -> αναγνώριση (FoodRecognizer)

Εδώ ορίζονται τα interfaces (Protocol). Επιλογή ανά component (2026-11-16): PHOTO_CONTENT_FILTER (none | demo | real)
για NSFW + food gate #2, PHOTO_RECOGNIZER (none | demo | olivegemma). Τα demo ενεργοποιούνται ΜΟΝΟ με
ENVIRONMENT=development (το DEMO_MODE=true είναι συντόμευση «όλα demo»). real: NSFW, face gate και food gate #2
φορτώνονται στην εκκίνηση (content_filter.py, face_gate.py)· αν αποτύχει οτιδήποτε, λείπουν και τα τρία. Χωρίς ρυθμισμένα και τα τρία, η φωτογραφία είναι «μη διαθέσιμη» (503), όχι απόρριψη: δεν
επεξεργάζεται τίποτα και δεν μετρά στο όριο απορρίψεων. Το ίδιο 503 όταν ο πραγματικός recognizer δεν φόρτωσε
(RecognizerUnavailable) και 503 photo_busy όταν η ουρά του είναι γεμάτη (RecognizerBusy).
Οι πραγματικές υλοποιήσεις ζουν στο ai_pipeline/vision/ (OliveGemma: olivegemma.py) και τηρούν τα ίδια Protocols.
"""
import io
import logging
import warnings
from dataclasses import dataclass
from typing import Literal, Mapping, Optional, Protocol, runtime_checkable

from PIL import Image, ImageStat

from ai_pipeline.vision.types import (FilterResult, RecognizedFood, RecognizerBusy,  # noqa: F401 (ξαναεξάγονται)
                                      RecognizerUnavailable)
from app.config import Settings

JPEG_SIGNATURE = b"\xff\xd8\xff"
REENCODE_QUALITY = 90
ComponentKind = Literal["demo", "real", "missing"]
PipelineKind = Literal["demo", "mixed", "real"]
log = logging.getLogger("pyramid.startup")


@dataclass(frozen=True)
class Screening:
    """Απόρριψη από NSFW / face / food gate, για το audit ΧΩΡΙΣ κωδικό παιδιού. Καμία αναφορά στην εικόνα."""
    stage: str
    reason: str
    scores: Mapping[str, float]


class PhotoRejected(Exception):
    """Ο λόγος πηγαίνει ΜΟΝΟ στο audit· το παιδί παίρνει πάντα το ίδιο 422 {"rejected": true}."""

    def __init__(self, reason: str, screening: Optional[Screening] = None):
        super().__init__(reason)
        self.reason = reason
        self.screening = screening


@runtime_checkable
class ContentFilter(Protocol):
    name: str
    version: str

    def allows(self, jpeg: bytes) -> bool:
        """True = επιτρέπεται. Οποιαδήποτε exception = απόρριψη (fail-closed).
        Προαιρετικά: evaluate(jpeg) -> FilterResult (απόφαση + σκορ για το audit)· αν υπάρχει, καλείται αυτό."""


@runtime_checkable
class FoodRecognizer(Protocol):
    version: str

    def recognize(self, jpeg: bytes) -> list[RecognizedFood]:
        """Μπορεί να σηκώσει RecognizerUnavailable (503) ή RecognizerBusy (503 photo_busy)· κάθε άλλη exception = απόρριψη.
        Προαιρετικά: is_demo (bool, προεπιλογή False) και ready (bool, προεπιλογή True· False = «μη διαθέσιμη»)."""


def component_kind(component: object) -> ComponentKind:
    if component is None:
        return "missing"
    return "demo" if getattr(component, "is_demo", False) else "real"


# ------------------------------------------------------------------ demo (μόνο ENVIRONMENT=development)

class DemoNsfwFilter:
    """DEMO: δεν υπάρχει μοντέλο NSFW· επιτρέπει τα πάντα. Μόνο για επίδειξη της ροής."""
    name, version, is_demo = "demo_nsfw", "demo-0", True

    def allows(self, jpeg: bytes) -> bool:
        return True


class DemoFaceGate:
    """DEMO: δεν υπάρχει μοντέλο προσώπου· επιτρέπει τα πάντα. Μόνο για επίδειξη της ροής."""
    name, version, is_demo = "demo_face", "demo-0", True

    def allows(self, jpeg: bytes) -> bool:
        return True


class DemoBrightnessFilter:
    """DEMO food gate #2: απορρίπτει εικόνα με μέση φωτεινότητα < 10 (σχεδόν μαύρη), για να δοκιμάζεται η απόρριψη."""
    name, version, is_demo = "demo_brightness", "demo-0", True
    MIN_MEAN = 10

    def allows(self, jpeg: bytes) -> bool:
        with Image.open(io.BytesIO(jpeg)) as img:
            return ImageStat.Stat(img.convert("L")).mean[0] >= self.MIN_MEAN


class DemoRecognizer:
    """DEMO: σταθερή πρόταση, ανεξάρτητα από την εικόνα, με εναλλακτικά («Μήπως είναι…»). Η τρίτη δεν υπάρχει στον
    πίνακα (food_id: null): το παιδί διαλέγει από τα alternatives ή ψάχνει."""
    version, is_demo = "demo-1", True

    def recognize(self, jpeg: bytes) -> list[RecognizedFood]:
        return [RecognizedFood("lentil soup", "φακές", 0.92, ("φασολάδα", "ρεβίθια")),
                RecognizedFood("bread", "ψωμί", 0.61, ("βρώμη",)),
                RecognizedFood("greek salad", "χωριάτικη σαλάτα", 0.55, ("ντομάτα", "φέτα"))]


# ------------------------------------------------------------------ pipeline

@dataclass(frozen=True)
class PhotoPipeline:
    nsfw: Optional[ContentFilter]
    food_gate: Optional[ContentFilter]
    recognizer: Optional[FoodRecognizer]
    max_bytes: int
    max_edge_px: int
    face_gate: Optional[ContentFilter] = None       # None = λείπει: φωτογραφία μη διαθέσιμη (fail-closed)

    @property
    def available(self) -> bool:
        """Όλα ρυθμισμένα ΚΑΙ ο recognizer έτοιμος (ένα πραγματικό μοντέλο που απέτυχε να φορτώσει = όχι)."""
        return (None not in (self.nsfw, self.face_gate, self.food_gate, self.recognizer)
                and bool(getattr(self.recognizer, "ready", True)))

    @property
    def versions(self) -> dict:
        return {"nsfw": getattr(self.nsfw, "version", None), "face": getattr(self.face_gate, "version", None),
                "food_gate": getattr(self.food_gate, "version", None),
                "recognizer": getattr(self.recognizer, "version", None)}

    @property
    def components(self) -> dict[str, ComponentKind]:
        """demo | real | missing ανά component, για το /admin/system-status."""
        return {"nsfw": component_kind(self.nsfw), "face": component_kind(self.face_gate),
                "food_gate": component_kind(self.food_gate), "recognizer": component_kind(self.recognizer)}

    @property
    def kind(self) -> PipelineKind:
        """Για το audit (pipeline): demo = όλα demo, real = όλα πραγματικά, mixed = κάποια demo. Μόνο όταν available."""
        kinds = set(self.components.values())
        return "demo" if kinds == {"demo"} else "real" if kinds == {"real"} else "mixed"

    @property
    def has_demo(self) -> bool:
        return "demo" in self.components.values()

    def prepare(self, raw: bytes) -> bytes:
        """Έλεγχος μορφής και νέα κωδικοποίηση στη RAM. Επιστρέφει νέο JPEG (χωρίς EXIF/μεταδεδομένα)."""
        if len(raw) > self.max_bytes:
            raise PhotoRejected("too_large")
        if not raw.startswith(JPEG_SIGNATURE):
            raise PhotoRejected("signature")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(raw)) as img:
                    if img.format != "JPEG":
                        raise PhotoRejected("format")
                    if max(img.size) > self.max_edge_px:      # από την κεφαλίδα, πριν την αποσυμπίεση
                        raise PhotoRejected("dimensions")
                    img.load()
                    out = io.BytesIO()
                    # comment=b"": αλλιώς το Pillow αντιγράφει το σχόλιο JPEG (COM) της αρχικής εικόνας
                    img.convert("RGB").save(out, format="JPEG", quality=REENCODE_QUALITY, comment=b"")
                    return out.getvalue()
        except PhotoRejected:
            raise
        except Exception:                                       # αλλοιωμένο αρχείο, bomb, οτιδήποτε: απόρριψη
            raise PhotoRejected("decode") from None

    def screen(self, jpeg: bytes) -> None:
        scores: dict[str, float] = {}
        for stage, f in (("nsfw", self.nsfw), ("face", self.face_gate), ("food_gate", self.food_gate)):
            reason = None
            if f is None:
                reason = f"{stage}_missing"
            else:
                try:
                    evaluate = getattr(f, "evaluate", None)
                    result = evaluate(jpeg) if evaluate is not None else FilterResult(f.allows(jpeg))
                    scores.update(result.scores)
                    if result.allowed is not True:
                        reason = stage
                except Exception:
                    reason = f"{stage}_error"
            if reason is not None:
                raise PhotoRejected(reason, Screening(stage, reason, scores))

    def recognize(self, jpeg: bytes) -> list[RecognizedFood]:
        if self.recognizer is None:
            raise PhotoRejected("recognizer_missing")
        try:
            found = list(self.recognizer.recognize(jpeg))
        except (RecognizerUnavailable, RecognizerBusy):          # 503, όχι απόρριψη (api/meals.py)
            raise
        except TimeoutError:
            raise PhotoRejected("recognizer_timeout") from None
        except Exception:
            raise PhotoRejected("recognizer_error") from None
        if not all(isinstance(r, RecognizedFood) and isinstance(r.alternatives, tuple)
                   and all(isinstance(a, str) for a in r.alternatives) for r in found):
            raise PhotoRejected("recognizer_error")
        return found


def build_recognizer(settings: Settings, foods: Optional[dict] = None) -> Optional[FoodRecognizer]:
    choice = settings.photo_recognizer
    if choice == "demo":
        return DemoRecognizer()
    if choice == "olivegemma":
        from ai_pipeline.vision.olivegemma import OliveGemmaRecognizer, load_label_map   # torch φορτώνεται lazy, στο load()
        foods = foods or {}
        label_map = load_label_map(settings.data_path(settings.OLIVEGEMMA_LABEL_MAP_CSV), foods.keys())
        recognizer = OliveGemmaRecognizer(
            settings.OLIVEGEMMA_DIR, label_map, foods, dtype=settings.OLIVEGEMMA_DTYPE,
            threads=settings.OLIVEGEMMA_THREADS, timeout_s=settings.OLIVEGEMMA_TIMEOUT_S, topk=settings.OLIVEGEMMA_TOPK,
            ingredients=settings.OLIVEGEMMA_INGREDIENTS, sha256=settings.OLIVEGEMMA_SHA256,
            max_queue=settings.OLIVEGEMMA_MAX_QUEUE)
        if settings.OLIVEGEMMA_PRELOAD:
            try:
                recognizer.load()
            except RecognizerUnavailable:                       # ήδη WARNING στο log· η φωτογραφία θα δίνει 503
                pass
        return recognizer
    return None


Filters = tuple[Optional[ContentFilter], Optional[ContentFilter], Optional[ContentFilter]]


def build_content_filters(settings: Settings) -> Filters:
    """(nsfw, face_gate, food_gate)."""
    choice = settings.photo_content_filter
    if choice == "demo":
        return DemoNsfwFilter(), DemoFaceGate(), DemoBrightnessFilter()
    if choice == "real":
        if settings.overridden_model_pins:                       # μόνο development (Settings._model_pin_guard)
            log.warning("photo_model_pins_overridden", extra={"fields": {"pins": settings.overridden_model_pins}})
        try:
            from ai_pipeline.vision.content_filter import EnsembleFoodGate, FalconsaiNsfwFilter, FilterLoadError
            from ai_pipeline.vision.face_gate import YuNetFaceGate
        except Exception as e:
            return _filters_unavailable(type(e).__name__)
        try:
            nsfw = FalconsaiNsfwFilter(settings.NSFW_DIR, revision=settings.NSFW_REVISION,
                                       sha256=settings.NSFW_SHA256, threshold=settings.NSFW_THRESHOLD)
            face_gate = YuNetFaceGate(settings.FACE_GATE_DIR, revision=settings.FACE_REVISION,
                                      sha256=settings.FACE_MODEL_SHA256, threshold=settings.FACE_THRESHOLD)
            food_gate = EnsembleFoodGate(settings.FOOD_GATE_METADATA, settings.FOOD_GATE_ONNX_DIR, settings.SIGLIP_DIR,
                                         metadata_sha256=settings.FOOD_GATE_METADATA_SHA256,
                                         siglip_revision=settings.SIGLIP_REVISION,
                                         siglip_sha256=settings.SIGLIP_SHA256)
        except FilterLoadError as e:
            return _filters_unavailable(str(e))
        except Exception as e:                                   # μόνο ο τύπος: το μήνυμα μπορεί να έχει path
            return _filters_unavailable(type(e).__name__)
        return nsfw, face_gate, food_gate
    return None, None, None


def _filters_unavailable(reason: str) -> tuple[None, None, None]:
    """Fail-closed: η εφαρμογή ξεκινά (κείμενο, αναζήτηση), η φωτογραφία δίνει 503."""
    log.warning("photo_content_filter_load_failed",
                extra={"fields": {"reason": reason, "effect": "photo_unavailable"}})
    return None, None, None


def build_photo_pipeline(settings: Settings, foods: Optional[dict] = None) -> PhotoPipeline:
    """foods: ο πίνακας τροφίμων (food_id -> name_el, food_group) για την αντιστοίχιση ετικετών του OliveGemma."""
    # Pillow: όριο pixels για κάθε εικόνα της διεργασίας (δίχτυ για decompression bombs, πέρα από τον έλεγχο πλευράς).
    Image.MAX_IMAGE_PIXELS = settings.PHOTO_MAX_EDGE_PX * settings.PHOTO_MAX_EDGE_PX
    nsfw, face_gate, food_gate = build_content_filters(settings)
    return PhotoPipeline(nsfw, food_gate, build_recognizer(settings, foods),
                         settings.MAX_PHOTO_BYTES, settings.PHOTO_MAX_EDGE_PX, face_gate=face_gate)
