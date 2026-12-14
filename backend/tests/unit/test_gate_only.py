"""PHOTO_RECOGNIZER=gate_only, PHOTO_RECOGNIZER_FALLBACK και το ίχνος ανά στάδιο (διαγνωστικά)."""
import pytest

from ai_pipeline.vision.types import FilterResult, RecognizedFood, RecognizerBusy, RecognizerUnavailable
from app.config import Settings
from app.services.diagnostics import env_overrides
from app.services.photo_pipeline import GateOnlyRecognizer, PhotoPipeline, PhotoRejected


class _Gate:
    version = "g"

    def __init__(self, allowed=True, boom=False):
        self.allowed, self.boom = allowed, boom

    def evaluate(self, jpeg: bytes) -> FilterResult:
        if self.boom:
            raise RuntimeError("x")
        return FilterResult(self.allowed, {"p": 0.5})


class _Rec:
    version = "rec@1"

    def __init__(self, ready=True, exc=None):
        self.ready, self.exc = ready, exc

    def recognize(self, jpeg: bytes):
        if self.exc:
            raise self.exc
        return [RecognizedFood("lentils", "φακές", 0.9)]


def _pipe(rec, fallback=False, **gates):
    g = {"nsfw": _Gate(), "food": _Gate(), "face": _Gate(), **gates}
    return PhotoPipeline(g["nsfw"], g["food"], rec, 1000, 448, face_gate=g["face"], recognizer_fallback=fallback)


def test_gate_only_recognizer_returns_nothing():
    r = GateOnlyRecognizer()
    assert r.recognize(b"x") == [] and r.recognizes is False and r.version == "gate_only"


def test_gate_only_pipeline_is_available_and_skips_recognition():
    p, trace = _pipe(GateOnlyRecognizer()), []
    assert p.available and p.unavailable_reasons == []
    p.screen(b"j", trace)
    assert p.recognize_traced(b"j", trace) == ([], False)
    assert [(e["stage"], e["status"]) for e in trace] == [("nsfw", "passed"), ("face", "passed"),
                                                          ("food_gate", "passed"), ("recognizer", "skipped")]
    assert trace[0]["scores"] == {"p": 0.5}


def test_screen_trace_stops_at_rejection_and_marks_errors():
    trace = []
    with pytest.raises(PhotoRejected):
        _pipe(_Rec(), face=_Gate(allowed=False)).screen(b"j", trace)
    assert [(e["stage"], e["status"]) for e in trace] == [("nsfw", "passed"), ("face", "rejected")]
    trace = []
    with pytest.raises(PhotoRejected):
        _pipe(_Rec(), nsfw=_Gate(boom=True)).screen(b"j", trace)
    assert trace == [{"stage": "nsfw", "status": "error", "ms": trace[0]["ms"], "detail": "RuntimeError"}]


def test_not_ready_recognizer_without_fallback_is_unavailable():
    p = _pipe(_Rec(ready=False))
    assert not p.available and p.unavailable_reasons == ["recognizer_not_ready"]


@pytest.mark.parametrize("rec,detail", [(_Rec(ready=False), "not_ready"),
                                        (_Rec(exc=RecognizerUnavailable("x")), "unavailable"),
                                        (_Rec(exc=TimeoutError()), "recognizer_timeout"),
                                        (_Rec(exc=ValueError()), "recognizer_error")])
def test_fallback_turns_recognizer_failure_into_gates_only(rec, detail):
    p, trace = _pipe(rec, fallback=True), []
    assert p.available
    assert p.recognize_traced(b"j", trace) == ([], False)
    assert trace[-1]["status"] == "error" and trace[-1]["detail"] == detail and trace[-1]["model"] == "rec@1"


def test_without_fallback_recognizer_errors_are_raised():
    with pytest.raises(RecognizerUnavailable):
        _pipe(_Rec(exc=RecognizerUnavailable("x"))).recognize_traced(b"j", [])
    with pytest.raises(PhotoRejected):
        _pipe(_Rec(exc=TimeoutError())).recognize_traced(b"j", [])


def test_busy_stays_busy_even_with_fallback():
    trace = []
    with pytest.raises(RecognizerBusy):
        _pipe(_Rec(exc=RecognizerBusy()), fallback=True).recognize_traced(b"j", trace)
    assert trace[-1]["detail"] == "busy"


def test_successful_recognition_is_traced():
    trace = []
    found, recognized = _pipe(_Rec()).recognize_traced(b"j", trace)
    assert recognized and len(found) == 1 and trace[-1]["status"] == "ok"


def test_env_overrides_lists_names_only(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("PHOTO_RECOGNIZER=gate_only\nLOG_LEVEL=INFO\nUNKNOWN_X=1\n")
    monkeypatch.setenv("PHOTO_RECOGNIZER", "none")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    monkeypatch.setenv("UNKNOWN_X", "2")
    assert env_overrides(Settings.model_construct(), env) == ["PHOTO_RECOGNIZER"]


def test_diagnostics_refused_in_production():
    with pytest.raises(ValueError, match="DIAGNOSTICS"):
        Settings(_env_file=None, ENVIRONMENT="production", DIAGNOSTICS=True, JWT_SECRET="x" * 64, ACCESS_KEY_PEPPER="z" * 64,
                 STAFF_TOTP_KEY="AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=", DATABASE_URL="postgresql+psycopg://u:p@h/db")
