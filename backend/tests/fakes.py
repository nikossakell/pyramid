"""Test-only fakes for the photo pipeline (the app has no demo components since 2026-12-04).

FakeNsfwFilter / FakeFaceGate allow everything; FakeBrightnessFilter (food gate #2) rejects an almost black image, so
rejections can be tested; FakeRecognizer returns a fixed suggestion list. They follow the Protocols of
app/services/photo_pipeline.py and are never importable from the app.
"""
import io

from PIL import Image, ImageStat

from ai_pipeline.vision.types import RecognizedFood
from app.services.photo_pipeline import PhotoPipeline


class FakeNsfwFilter:
    name, version = "fake_nsfw", "fake-0"

    def allows(self, jpeg: bytes) -> bool:
        return True


class FakeFaceGate:
    name, version = "fake_face", "fake-0"

    def allows(self, jpeg: bytes) -> bool:
        return True


class FakeBrightnessFilter:
    """Rejects an image whose mean brightness is below 10 (almost black)."""
    name, version = "fake_brightness", "fake-0"
    MIN_MEAN = 10

    def allows(self, jpeg: bytes) -> bool:
        with Image.open(io.BytesIO(jpeg)) as img:
            return ImageStat.Stat(img.convert("L")).mean[0] >= self.MIN_MEAN


class FakeRecognizer:
    """Fixed suggestions, whatever the image. The third label is not in the label map (food_id null)."""
    version = "fake-1"

    def recognize(self, jpeg: bytes) -> list[RecognizedFood]:
        return [RecognizedFood("lentil soup", "φακές", 0.92, ("φασολάδα", "ρεβίθια")),
                RecognizedFood("bread", "ψωμί", 0.61, ("βρώμη",)),
                RecognizedFood("greek salad", "χωριάτικη σαλάτα", 0.55, ("ντομάτα", "φέτα"))]


def fake_filters():
    """(nsfw, face_gate, food_gate)"""
    return FakeNsfwFilter(), FakeFaceGate(), FakeBrightnessFilter()


def fake_pipeline(settings, recognizer=None, nsfw=None, face_gate=None, food_gate=None) -> PhotoPipeline:
    n, f, g = fake_filters()
    return PhotoPipeline(nsfw or n, food_gate or g, recognizer or FakeRecognizer(), settings.MAX_PHOTO_BYTES,
                         settings.PHOTO_MAX_EDGE_PX, face_gate=face_gate or f)


def install_fake_pipeline(app, **components) -> None:
    app.state.photo_pipeline = fake_pipeline(app.state.settings, **components)
