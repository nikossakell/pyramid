"""Face gate (ai_pipeline/vision/face_gate.py) με ΨΕΥΤΙΚΟ μοντέλο: pins, 503, δύο κλίμακες, κατώφλι, fail-closed.
Σειρά και audit μαζί με τα άλλα φίλτρα: tests/unit/test_content_filter.py (test_order_same_422_and_audit)."""
import dataclasses
import hashlib
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError

from ai_pipeline.vision import content_filter, face_gate
from ai_pipeline.vision.content_filter import FilterLoadError
from app.db.models import AuditLog
from tests.fakes import FakeRecognizer
from tests.api.conftest import add_participant, build_app, login, make_settings
from tests.api.photos import FACE_MODEL_BYTES, FACE_REV, face_model_dir, fake_face_gate, jpeg

MODELS = Path(__file__).resolve().parents[3] / "models" / "face_gate"


@pytest.fixture
def face_dir(tmp_path):
    return face_model_dir(tmp_path / "face")


def solid_jpeg(size):
    out = io.BytesIO()
    Image.new("RGB", size, (120, 80, 40)).save(out, format="JPEG")
    return out.getvalue()


# ---------------------------------------------------------------- φόρτωση και pins

@pytest.mark.parametrize("change, code", [({"revision": "e" * 40}, "revision_mismatch"),
                                          ({"sha256": "0" * 64}, "sha256_mismatch")])
def test_pins(face_dir, change, code):
    with pytest.raises(FilterLoadError, match=code):
        fake_face_gate(face_dir, **change)


def test_missing_files(face_dir):
    (face_dir / face_gate.MODEL_FILE).unlink()
    with pytest.raises(FilterLoadError, match="file_missing"):
        fake_face_gate(face_dir)
    (face_dir / "REVISION.txt").unlink()
    with pytest.raises(FilterLoadError, match="revision_missing"):
        fake_face_gate(face_dir)


def test_version_names_the_pinned_revision(face_dir):
    assert fake_face_gate(face_dir).version == f"yunet-2026may@{FACE_REV}"


def test_pins_can_change_only_in_development():
    for environment in ("test", "production"):
        for pin in ("FACE_REVISION", "FACE_MODEL_SHA256"):
            with pytest.raises(ValidationError, match=pin):
                make_settings(ENVIRONMENT=environment, **{pin: "e" * (40 if pin == "FACE_REVISION" else 64)})
    assert make_settings(ENVIRONMENT="development", FACE_REVISION=FACE_REV).overridden_model_pins == ["FACE_REVISION"]


@pytest.mark.skipif(not MODELS.is_dir(), reason=f"face model folder is missing: {MODELS}")
def test_default_pins_match_the_downloaded_model():
    s = make_settings()
    assert (MODELS / "REVISION.txt").read_text(encoding="utf-8").strip() == s.FACE_REVISION
    assert hashlib.sha256((MODELS / face_gate.MODEL_FILE).read_bytes()).hexdigest() == s.FACE_MODEL_SHA256
    assert s.FACE_GATE_DIR == MODELS


def test_wrong_sha_at_startup_gives_503(face_dir, monkeypatch, caplog):
    """NSFW και food gate φορτώνουν (ψεύτικα), το face gate έχει λάθος sha256: λείπουν και τα τρία, 503, καμία απόρριψη."""
    monkeypatch.setattr(content_filter, "FalconsaiNsfwFilter", lambda *a, **k: object())
    monkeypatch.setattr(content_filter, "EnsembleFoodGate", lambda *a, **k: object())
    app = build_app(ENVIRONMENT="development", PHOTO_CONTENT_FILTER="real",
                    FACE_GATE_DIR=face_dir, FACE_REVISION=FACE_REV)
    app.state.photo_pipeline = dataclasses.replace(app.state.photo_pipeline, recognizer=FakeRecognizer())
    assert app.state.photo_pipeline.components == {"nsfw": "missing", "face": "missing", "food_gate": "missing",
                                                   "recognizer": "real"}
    with TestClient(app) as client:
        headers = login(client, add_participant(app)[1])
        r = client.post("/api/v1/meals/photo", content=jpeg(), headers={**headers, "Content-Type": "image/jpeg"})
    assert r.status_code == 503 and r.json() == {"photo_unavailable": True}
    logged = {rec.getMessage(): rec.fields for rec in caplog.records if hasattr(rec, "fields")}
    assert logged["photo_content_filter_load_failed"]["reason"] == "sha256_mismatch"
    with app.state.sessionmaker() as s:
        assert s.query(AuditLog).filter_by(event="photo_rejected").count() == 0


def test_default_threshold_is_the_stage_d_value():
    assert make_settings().FACE_THRESHOLD == 0.75              # Απόφαση 19 του 2026-12-01_face_gate


def test_settings_and_module_read_the_shared_params_file():
    """Μία πηγή με τον browser (face_gate_params.json): καμία τιμή αντιγραμμένη στον κώδικα."""
    import json
    from ai_pipeline.vision.face_gate_params import PARAMS_FILE
    params = json.loads(PARAMS_FILE.read_text(encoding="utf-8"))
    assert set(params) == {"_doc", "model_file", "revision", "sha256", "threshold", "small_side"}
    s = make_settings()
    assert (s.FACE_THRESHOLD, s.FACE_REVISION, s.FACE_MODEL_SHA256) == (params["threshold"], params["revision"],
                                                                       params["sha256"])
    assert (face_gate.MODEL_FILE, face_gate.SMALL_SIDE) == (params["model_file"], params["small_side"])
    assert isinstance(params["small_side"], int) and isinstance(params["threshold"], float)


def test_matching_pins_load_through_the_loader(face_dir):
    seen = []
    gate = face_gate.YuNetFaceGate(face_dir, revision=FACE_REV, sha256=hashlib.sha256(FACE_MODEL_BYTES).hexdigest(),
                                   threshold=0.7, loader=lambda path: seen.append(path.name) or (lambda x: {}))
    assert seen == [face_gate.MODEL_FILE] and gate.threshold == 0.7


# ---------------------------------------------------------------- δύο κλίμακες

@pytest.mark.parametrize("size, shapes", [
    ((448, 448), [(1, 3, 448, 448), (1, 3, 160, 160)]),
    ((448, 200), [(1, 3, 224, 448), (1, 3, 96, 160)]),        # 160×71, συμπλήρωση στο πολλαπλάσιο του 32
    ((200, 448), [(1, 3, 448, 224), (1, 3, 160, 96)]),
    ((161, 100), [(1, 3, 128, 192), (1, 3, 128, 160)]),
    ((160, 160), [(1, 3, 160, 160)]),                         # ποτέ μεγέθυνση: μία κλίμακα
    ((64, 48), [(1, 3, 64, 64)]),
])
def test_two_scales(face_dir, size, shapes):
    seen = []
    fake_face_gate(face_dir, seen=seen).evaluate(solid_jpeg(size))
    assert seen == shapes


def test_scales_keep_aspect_and_never_upscale():
    big, small = face_gate.scales(Image.new("RGB", (448, 200)))
    assert big.shape == (200, 448, 3) and small.shape == (71, 160, 3) and small.dtype == big.dtype
    assert [a.shape for a in face_gate.scales(Image.new("L", (120, 90)))] == [(90, 120, 3)]


def test_maximum_over_both_scales(face_dir):
    def score(x):                                             # πρόσωπο μόνο στη μικρή κλίμακα (γεμίζει το καρέ)
        return 0.8 if x.shape[2] == 160 else 0.3
    result = fake_face_gate(face_dir, score).evaluate(solid_jpeg((448, 448)))
    assert result.allowed is False and result.scores == {"face_max": 0.8}


# ---------------------------------------------------------------- κατώφλι και τιμές

def test_score_equal_to_threshold_rejects(face_dir):
    assert fake_face_gate(face_dir, 0.5, threshold=0.5).evaluate(jpeg()).allowed is False
    assert fake_face_gate(face_dir, 0.4999, threshold=0.5).evaluate(jpeg()).allowed is True


@pytest.mark.parametrize("value, allowed", [(-0.5, True), (1.5, False)])
def test_out_of_range_outputs_are_clamped_like_opencv(face_dir, value, allowed):
    result = fake_face_gate(face_dir, value).evaluate(jpeg())
    assert result.allowed is allowed and 0 <= result.scores["face_max"] <= 1


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_non_finite_outputs_raise(face_dir, bad):
    with pytest.raises(ValueError):
        fake_face_gate(face_dir, bad).evaluate(jpeg())


def test_audit_scores_have_only_the_maximum(face_dir):
    result = fake_face_gate(face_dir, 0.91234).evaluate(jpeg())
    assert result.scores == {"face_max": 0.912}                # καμία συντεταγμένη, κανένα πλήθος


def test_pillow_bilinear_fixture_matches_installed_pillow():
    """Το frontend μεταφέρει το Pillow BILINEAR (pillowBilinear)· αν αλλάξει η έκδοση του Pillow, αυτό αποτυγχάνει."""
    import json
    import numpy as np
    cases = json.loads((Path(__file__).parents[1] / "fixtures" / "pillow_bilinear_cases.json").read_text(encoding="utf-8"))
    for case in cases["cases"]:
        (w, h), (ow, oh) = case["size"], case["out"]
        y, x, c = np.mgrid[0:h, 0:w, 0:3]
        rgb = ((x * 37 + y * 91 + c * 53 + (x * y) % 17) % 256).astype(np.uint8)
        out = np.asarray(Image.fromarray(rgb).resize((ow, oh), Image.BILINEAR))
        assert hashlib.sha256(out.tobytes()).hexdigest() == case["sha256_rgb_out"], case["name"]
