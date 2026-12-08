"""PHOTO_RECOGNIZER=gate_only: τα gates τρέχουν, ο recognizer δεν δίνει προτάσεις και το /meals/photo λέει recognized=false."""
from app.services.photo_pipeline import GateOnlyRecognizer, PhotoPipeline


class _Allow:
    name = version = "allow"

    def allows(self, jpeg: bytes) -> bool:
        return True


def test_gate_only_recognizer_returns_nothing():
    r = GateOnlyRecognizer()
    assert r.recognize(b"x") == [] and r.recognizes is False and r.version == "gate_only"


def test_gate_only_pipeline_is_available():
    p = PhotoPipeline(_Allow(), _Allow(), GateOnlyRecognizer(), 1000, 448, face_gate=_Allow())
    assert p.available and p.components["recognizer"] == "real"
