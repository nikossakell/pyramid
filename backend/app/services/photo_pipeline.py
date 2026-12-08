"""
app/services/photo_pipeline.py — φωτογραφία γεύματος: ΜΟΝΟ στη RAM, ποτέ σε δίσκο, βάση ή log (R4, Κανόνες 7-8).

Σειρά (κάθε βήμα απορρίπτει με PhotoRejected· fail-closed σε κάθε σφάλμα):
    πρόσβαση (JWT, ομάδα ελέγχου, αναστολή)          — στο api/meals.py, πριν διαβαστεί το σώμα
    μορφή: Content-Type image/jpeg, ≤ MAX_PHOTO_BYTES, υπογραφή FF D8 FF, Pillow (MAX_IMAGE_PIXELS, μεγαλύτερη
           πλευρά ≤ PHOTO_MAX_EDGE_PX ελεγμένη ΠΡΙΝ την αποσυμπίεση), νέα κωδικοποίηση JPEG στη RAM (χωρίς EXIF)
    NSFW (ContentFilter) -> πρόσωπο (ContentFilter, face gate) -> food / non-food #2 (ContentFilter)
    -> αναγνώριση (FoodRecognizer)

Εδώ ορίζονται τα interfaces (Protocol). Choice per component: PHOTO_CONTENT_FILTER (none | real) for NSFW + face
gate + food gate #2, PHOTO_RECOGNIZER (none | gate_only | olivegemma; gate_only = χωρίς αναγνώριση, μετά τα gates το παιδί γράφει τι είναι); there are no demo components (removed 2026-12-04; test
fakes live in backend/tests/fakes.py). real: NSFW, face gate και food gate #2
φορτώνονται στην εκκίνηση (content_filter.py, face_gate.py)· αν αποτύχει οτιδήποτε, λείπουν και τα τρία. Χωρίς ρυθμισμένα και τα τρία, η φωτογραφία είναι «μη διαθέσιμη» (503), όχι απόρριψη: δεν
επεξεργάζεται τίποτα και δεν μετρά στο όριο απορρίψεων. Το ίδιο 503 όταν ο πραγματικός recognizer δεν φόρτωσε
(RecognizerUnavailable) και 503 photo_busy όταν η ουρά του είναι γεμάτη (RecognizerBusy).
Οι πραγματικές υλοποιήσεις ζουν στο ai_pipeline/vision/ (OliveGemma: olivegemma.py) και τηρούν τα ίδια Protocols.
"""
import io
import logging
import time
import warnings
from dataclasses import dataclass
from typing import Literal, Mapping, Optional, Protocol, runtime_checkable

from PIL import Image

from ai_pipeline.vision.types import (FilterResult, RecognizedFood, RecognizerBusy,  # noqa: F401 (ξαναεξάγονται)
                                      RecognizerUnavailable)
from app.config import Settings

JPEG_SIGNATURE = b"\xff\xd8\xff"
REENCODE_QUALITY = 90
ComponentKind = Literal["real", "missing"]
log = logging.getLogger("pyramid.startup")

# Ίχνος ανά στάδιο για τα διαγνωστικά και το log (photo_stages): {stage, status, ms[, detail][, scores]}.
# status: passed | rejected | error | ok | skipped. Τα "scores" μένουν ΜΟΝΟ στο log του server (R1), ποτέ στον client.
Trace = list[dict]


def elapsed_ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 1)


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
        Προαιρετικά: ready (bool, προεπιλογή True· False = «μη διαθέσιμη»)."""


def component_kind(component: object) -> ComponentKind:
    return "missing" if component is None else "real"


# ------------------------------------------------------------------ pipeline

@dataclass(frozen=True)
class PhotoPipeline:
    nsfw: Optional[ContentFilter]
    food_gate: Optional[ContentFilter]
    recognizer: Optional[FoodRecognizer]
    max_bytes: int
    max_edge_px: int
    face_gate: Optional[ContentFilter] = None       # None = λείπει: φωτογραφία μη διαθέσιμη (fail-closed)
    recognizer_fallback: bool = False               # PHOTO_RECOGNIZER_FALLBACK

    @property
    def recognizer_ready(self) -> bool:
        return self.recognizer is not None and bool(getattr(self.recognizer, "ready", True))

    @property
    def available(self) -> bool:
        """Όλα ρυθμισμένα ΚΑΙ ο recognizer έτοιμος (ένα πραγματικό μοντέλο που απέτυχε να φορτώσει = όχι, εκτός αν
        υπάρχει recognizer_fallback: τότε αρκούν τα gates και ένας ρυθμισμένος recognizer)."""
        return (None not in (self.nsfw, self.face_gate, self.food_gate, self.recognizer)
                and (self.recognizer_ready or self.recognizer_fallback))

    @property
    def unavailable_reasons(self) -> list[str]:
        """Γιατί η φωτογραφία είναι μη διαθέσιμη (κλειστές τιμές, για log και διαγνωστικά). Κενό = διαθέσιμη."""
        out = [f"{n}_missing" for n, c in (("nsfw", self.nsfw), ("face", self.face_gate), ("food_gate", self.food_gate),
                                            ("recognizer", self.recognizer)) if c is None]
        if self.recognizer is not None and not self.recognizer_ready and not self.recognizer_fallback:
            out.append("recognizer_not_ready")
        return out

    @property
    def versions(self) -> dict:
        return {"nsfw": getattr(self.nsfw, "version", None), "face": getattr(self.face_gate, "version", None),
                "food_gate": getattr(self.food_gate, "version", None),
                "recognizer": getattr(self.recognizer, "version", None)}

    @property
    def components(self) -> dict[str, ComponentKind]:
        """real | missing ανά component, για το /admin/system-status."""
        return {"nsfw": component_kind(self.nsfw), "face": component_kind(self.face_gate),
                "food_gate": component_kind(self.food_gate), "recognizer": component_kind(self.recognizer)}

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

    def screen(self, jpeg: bytes, trace: Optional[Trace] = None) -> None:
        scores: dict[str, float] = {}
        for stage, f in (("nsfw", self.nsfw), ("face", self.face_gate), ("food_gate", self.food_gate)):
            reason, status, detail, stage_scores = None, "passed", None, {}
            t0 = time.perf_counter()
            if f is None:
                reason, status, detail = f"{stage}_missing", "error", "missing"
            else:
                try:
                    evaluate = getattr(f, "evaluate", None)
                    result = evaluate(jpeg) if evaluate is not None else FilterResult(f.allows(jpeg))
                    stage_scores = dict(result.scores)
                    scores.update(result.scores)
                    if result.allowed is not True:
                        reason, status = stage, "rejected"
                except Exception as e:
                    reason, status, detail = f"{stage}_error", "error", type(e).__name__
            if trace is not None:
                entry: dict = {"stage": stage, "status": status, "ms": elapsed_ms(t0)}
                if detail:
                    entry["detail"] = detail
                if stage_scores:
                    entry["scores"] = {k: round(float(v), 4) for k, v in stage_scores.items()}
                trace.append(entry)
            if reason is not None:
                raise PhotoRejected(reason, Screening(stage, reason, scores))

    def recognize_traced(self, jpeg: bytes, trace: Trace) -> tuple[list[RecognizedFood], bool]:
        """(προτάσεις, recognized). gate_only → ([], False). Με recognizer_fallback, recognizer μη έτοιμος / μη
        διαθέσιμος / timeout / σφάλμα → ([], False) αντί για 503 ή απόρριψη. RecognizerBusy μένει 503 (δοκίμασε ξανά)."""
        model = getattr(self.recognizer, "version", None)
        if self.recognizer is not None and getattr(self.recognizer, "recognizes", True) is False:
            trace.append({"stage": "recognizer", "status": "skipped", "ms": 0.0, "detail": "gate_only", "model": model})
            return [], False
        if self.recognizer is not None and not self.recognizer_ready:
            trace.append({"stage": "recognizer", "status": "error", "ms": 0.0, "detail": "not_ready", "model": model})
            if self.recognizer_fallback:
                return [], False
            raise RecognizerUnavailable("not_ready")
        t0 = time.perf_counter()
        try:
            found = self.recognize(jpeg)
        except RecognizerBusy:
            trace.append({"stage": "recognizer", "status": "error", "ms": elapsed_ms(t0), "detail": "busy", "model": model})
            raise
        except RecognizerUnavailable:
            trace.append({"stage": "recognizer", "status": "error", "ms": elapsed_ms(t0), "detail": "unavailable",
                          "model": model})
            if self.recognizer_fallback:
                return [], False
            raise
        except PhotoRejected as e:                          # recognizer_missing / _timeout / _error
            trace.append({"stage": "recognizer", "status": "error", "ms": elapsed_ms(t0), "detail": e.reason, "model": model})
            if self.recognizer_fallback and e.reason != "recognizer_missing":
                return [], False
            raise
        trace.append({"stage": "recognizer", "status": "ok", "ms": elapsed_ms(t0), "detail": f"{len(found)}_found",
                      "model": model})
        return found, True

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


class GateOnlyRecognizer:
    """PHOTO_RECOGNIZER=gate_only: χωρίς μοντέλο αναγνώρισης. Η φωτογραφία περνά NSFW -> face -> food gate και, αν
    είναι φαγητό, δεν δίνει προτάσεις: το /meals/photo απαντά recognized=false και ο client πάει στο «Γράψε»."""
    version = "gate_only"
    recognizes = False

    def recognize(self, jpeg: bytes) -> list[RecognizedFood]:
        return []


def build_recognizer(settings: Settings) -> Optional[FoodRecognizer]:
    if settings.PHOTO_RECOGNIZER == "gate_only":
        return GateOnlyRecognizer()
    if settings.PHOTO_RECOGNIZER == "olivegemma":
        from ai_pipeline.vision.olivegemma import OliveGemmaRecognizer   # torch φορτώνεται lazy, στο load()
        # Label map and foods arrive from the food catalog (CatalogStore.on_reload -> set_foods); empty until then.
        recognizer = OliveGemmaRecognizer(
            settings.OLIVEGEMMA_DIR, {}, {}, dtype=settings.OLIVEGEMMA_DTYPE,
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
    if settings.PHOTO_CONTENT_FILTER == "real":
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


def build_photo_pipeline(settings: Settings) -> PhotoPipeline:
    """The recognizer gets the foods and label map from the food catalog when it loads (see app/main.py)."""
    # Pillow: όριο pixels για κάθε εικόνα της διεργασίας (δίχτυ για decompression bombs, πέρα από τον έλεγχο πλευράς).
    Image.MAX_IMAGE_PIXELS = settings.PHOTO_MAX_EDGE_PX * settings.PHOTO_MAX_EDGE_PX
    nsfw, face_gate, food_gate = build_content_filters(settings)
    return PhotoPipeline(nsfw, food_gate, build_recognizer(settings),
                         settings.MAX_PHOTO_BYTES, settings.PHOTO_MAX_EDGE_PX, face_gate=face_gate,
                         recognizer_fallback=settings.PHOTO_RECOGNIZER_FALLBACK)
