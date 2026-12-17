"""
Component choice: PHOTO_RECOGNIZER (none | olivegemma) / PHOTO_CONTENT_FILTER (none | real), 503 photo_unavailable /
photo_busy without a rejection, audit, system-status. Fake filters and recognizer: tests/fakes.py.
"""
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from ai_pipeline.vision.types import RecognizedFood, RecognizerBusy, RecognizerUnavailable
from app.db.models import AuditLog
from app.main import create_app
from app.services.photo_pipeline import PhotoPipeline, build_photo_pipeline
from tests.api.conftest import LOCAL_CLIENT, add_participant, admin_headers, build_app, login, make_settings
from tests.api.photos import jpeg

PHOTO = "/api/v1/meals/photo"


class RealRecognizer:
    version = "real-test"

    def __init__(self, result=None):
        self.result = result

    def recognize(self, jpeg_bytes):
        if isinstance(self.result, Exception):
            raise self.result
        return self.result or [RecognizedFood("lentil soup", "φακές", 1.0)]


def post(client, headers, body=jpeg()):
    return client.post(PHOTO, content=body, headers={**headers, "Content-Type": "image/jpeg"})


# ---------------------------------------------------------------- ρυθμίσεις

def test_defaults_are_none():
    s = make_settings()
    assert (s.PHOTO_RECOGNIZER, s.PHOTO_CONTENT_FILTER) == ("none", "none")


@pytest.mark.parametrize("environment", ["test", "development"])
@pytest.mark.parametrize("overrides", [{"PHOTO_RECOGNIZER": "demo"}, {"PHOTO_CONTENT_FILTER": "demo"}])
def test_demo_values_no_longer_exist(environment, overrides):
    """Since 2026-12-04 the only values are none | real and none | olivegemma, in every environment."""
    with pytest.raises(ValidationError):
        make_settings(ENVIRONMENT=environment, **overrides)


def test_real_components_allowed_everywhere_and_olivegemma_needs_no_weights_to_configure(tmp_path):
    """Ο recognizer olivegemma ρυθμίζεται χωρίς βάρη (lazy)· χωρίς φάκελο η φωτογραφία είναι 503, όχι σφάλμα εκκίνησης."""
    s = make_settings(PHOTO_RECOGNIZER="olivegemma", PHOTO_CONTENT_FILTER="real", OLIVEGEMMA_DIR=tmp_path / "none",
                      NSFW_DIR=tmp_path / "none")
    app = create_app(s)
    pipeline = app.state.photo_pipeline
    assert pipeline.components == {"nsfw": "missing", "face": "missing", "food_gate": "missing", "recognizer": "real"}
    assert pipeline.available is False and pipeline.versions["recognizer"] == "OliveGemma-3B@unknown"


def test_preload_failure_marks_recognizer_not_ready(tmp_path, caplog):
    s = make_settings(ENVIRONMENT="development", PHOTO_RECOGNIZER="olivegemma",
                      OLIVEGEMMA_DIR=tmp_path / "none", OLIVEGEMMA_PRELOAD=True)
    pipeline = build_photo_pipeline(s)
    assert pipeline.recognizer.ready is False and pipeline.available is False
    assert any(r.getMessage() == "olivegemma_load_failed" for r in caplog.records)


def test_recognizer_takes_label_map_and_foods_from_the_food_tables(tmp_path):
    """The label map lives in the database (olivegemma_label_map); the recognizer follows the catalog."""
    app = build_app(PHOTO_RECOGNIZER="olivegemma", OLIVEGEMMA_DIR=tmp_path)
    rec = app.state.photo_pipeline.recognizer
    assert rec.label_map == {} and rec.foods == {}                     # nothing until the catalog loads
    catalog = app.state.catalog_store.current()
    assert rec.label_map == catalog.label_map and rec.label_map["lentil soup"] == "lentils"
    assert set(rec.foods) == set(catalog.foods)
    app.state.engine.dispose()


# ---------------------------------------------------------------- pipeline components

def test_pipeline_components():
    real = PhotoPipeline(RealRecognizer(), RealRecognizer(), RealRecognizer(), 1, 448, face_gate=RealRecognizer())
    assert set(real.components.values()) == {"real"} and real.available
    missing = PhotoPipeline(None, None, RealRecognizer(), 1, 448)
    assert missing.available is False and missing.components["nsfw"] == "missing"
    no_face = PhotoPipeline(RealRecognizer(), RealRecognizer(), RealRecognizer(), 1, 448)   # χωρίς face gate: 503
    assert no_face.available is False and no_face.components["face"] == "missing"


# ---------------------------------------------------------------- API

def _mixed_app(recognizer):
    """Fake filters (tests/fakes.py) with the given recognizer."""
    app = build_app(fake_photo=True)
    from dataclasses import replace
    app.state.photo_pipeline = replace(app.state.photo_pipeline, recognizer=recognizer)
    return app


def test_pipeline_audit_and_status_show_components():
    app = _mixed_app(RealRecognizer())
    admin = admin_headers(app, "oncall")
    with TestClient(app, client=LOCAL_CLIENT) as client:
        headers = login(client, add_participant(app)[1])
        assert client.get("/api/v1/me", headers=headers).json()["photo_status"] == "available"
        r = post(client, headers)
        assert r.status_code == 200 and r.json()["suggestions"][0]["food_id"] == "lentils"
        status = client.get("/api/v1/admin/system-status", headers=admin).json()
    assert "demo_mode" not in status
    assert status["photo_components"] == {"nsfw": "real", "face": "real", "food_gate": "real", "recognizer": "real"}
    assert status["services"]["photo_pipeline"] == "available"
    assert status["versions"]["models"]["recognizer"] == "real-test"
    with app.state.sessionmaker() as s:
        a = s.query(AuditLog).filter_by(event="photo_processed").one()
        assert a.payload["pipeline"] == "real" and a.payload["model_id"] == "real-test"


@pytest.mark.parametrize("error, body", [(RecognizerUnavailable("load_failed"), {"photo_unavailable": True}),
                                         (RecognizerBusy(), {"photo_busy": True})])
def test_unavailable_and_busy_are_503_not_rejections(error, body):
    app = _mixed_app(RealRecognizer(error))
    with TestClient(app) as client:
        headers = login(client, add_participant(app)[1])
        r = post(client, headers)
        assert r.status_code == 503 and r.json() == body
    with app.state.sessionmaker() as s:
        assert s.query(AuditLog).filter(AuditLog.event.like("photo_%")).count() == 0   # δεν μετρά στην αναστολή


def test_recognizer_timeout_is_a_rejection_with_reason_in_audit_only():
    app = _mixed_app(RealRecognizer(TimeoutError("olivegemma_timeout")))
    with TestClient(app) as client:
        headers = login(client, add_participant(app)[1])
        r = post(client, headers)
        assert r.status_code == 422 and r.json() == {"rejected": True}
    with app.state.sessionmaker() as s:
        assert s.query(AuditLog).filter_by(event="photo_rejected").one().payload["reason"] == "recognizer_timeout"


def test_components_in_response_only_when_recognizer_gives_them():
    found = [RecognizedFood("lentil soup", "φακές", 1.0, (), ("lentils", "onion", "3 carrots"))]
    app = _mixed_app(RealRecognizer(found))
    with TestClient(app) as client:
        headers = login(client, add_participant(app)[1])
        body = post(client, headers).json()
    assert body["suggestions"][0]["components"] == ["lentils", "onion"]          # το «3 carrots» δεν περνά (R1)
    app = _mixed_app(RealRecognizer())
    with TestClient(app) as client:
        headers = login(client, add_participant(app)[1])
        assert post(client, headers).json()["suggestions"][0]["components"] is None
