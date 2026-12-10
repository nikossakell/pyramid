"""DIAGNOSTICS: ίχνος ανά στάδιο στο /meals/photo (χωρίς σκορ), fallback του recognizer, GET /diagnostics."""
import dataclasses

import pytest

from ai_pipeline.vision.types import RecognizerUnavailable
from app.services.photo_pipeline import GateOnlyRecognizer
from tests.fakes import install_fake_pipeline

from .conftest import add_participant, build_app, login
from .photos import dark_jpeg, jpeg

PHOTO = "/api/v1/meals/photo"


class _Down:
    version = "olivegemma@x"
    ready = True

    def recognize(self, jpeg):
        raise RecognizerUnavailable("load_failed")


def _child(app, client):
    _, key = add_participant(app)
    return login(client, key)


@pytest.fixture
def diag_app():
    from fastapi.testclient import TestClient
    app = build_app(fake_photo=True, DIAGNOSTICS=True)
    with TestClient(app) as c:
        yield app, c, _child(app, c)


def _post(c, h, body):
    return c.post(PHOTO, content=body, headers={**h, "Content-Type": "image/jpeg"})


def _stages(body):
    return [(e["stage"], e["status"]) for e in body["diagnostics"]["stages"]]


def test_success_has_stages_without_scores(diag_app):
    app, c, h = diag_app
    body = _post(c, h, jpeg()).json()
    assert body["recognized"] is True
    assert _stages(body) == [("format", "passed"), ("nsfw", "passed"), ("face", "passed"), ("food_gate", "passed"),
                             ("recognizer", "ok")]
    assert all("scores" not in e for e in body["diagnostics"]["stages"])


def test_rejection_shows_the_stage(diag_app):
    app, c, h = diag_app
    r = _post(c, h, dark_jpeg())
    assert r.status_code == 422 and r.json()["rejected"] is True
    assert _stages(r.json())[-1] == ("food_gate", "rejected")


def test_gate_only(diag_app):
    app, c, h = diag_app
    install_fake_pipeline(app, recognizer=GateOnlyRecognizer())
    body = _post(c, h, jpeg()).json()
    assert body["recognized"] is False and body["suggestions"] == []
    assert _stages(body)[-1] == ("recognizer", "skipped")


def test_recognizer_down_with_fallback_passes_gates(diag_app):
    app, c, h = diag_app
    install_fake_pipeline(app, recognizer=_Down())
    app.state.photo_pipeline = dataclasses.replace(app.state.photo_pipeline, recognizer_fallback=True)
    r = _post(c, h, jpeg())
    assert r.status_code == 200 and r.json()["recognized"] is False
    assert _stages(r.json())[-2:] == [("food_gate", "passed"), ("recognizer", "error")]
    assert r.json()["diagnostics"]["stages"][-1]["detail"] == "unavailable"


def test_recognizer_down_without_fallback_is_503_with_stages(diag_app):
    app, c, h = diag_app
    install_fake_pipeline(app, recognizer=_Down())
    r = _post(c, h, jpeg())
    assert r.status_code == 503 and r.json()["photo_unavailable"] is True
    assert r.json()["diagnostics"]["unavailable"] == ["recognizer_unavailable"]
    assert _stages(r.json())[-1] == ("recognizer", "error")


def test_no_diagnostics_by_default(client, child):
    _, _, h = child
    r = client.get("/api/v1/diagnostics", headers=h)
    assert r.status_code == 404


def test_diagnostics_endpoint(diag_app):
    app, c, h = diag_app
    body = c.get("/api/v1/diagnostics", headers=h).json()
    assert body["database"] == "ok" and body["foods"] > 0
    assert body["photo"]["available"] is True and body["photo"]["components"]["recognizer"] == "real"
    assert body["llm"]["status"] == "not_configured"
    assert c.get("/api/v1/diagnostics").status_code == 401


def test_feedback_has_llm_status_only_with_diagnostics(diag_app, client, child):
    app, c, h = diag_app
    body = c.get("/api/v1/feedback/today", headers=h).json()
    assert body["diagnostics"]["llm"] == "not_configured"
    assert all(set(m) == {"source", "reason"} for m in body["diagnostics"]["messages"])
    _, _, h2 = child
    assert "diagnostics" not in client.get("/api/v1/feedback/today", headers=h2).json()
