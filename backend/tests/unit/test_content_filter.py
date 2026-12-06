"""NSFW + face gate + food gate #2 με ΨΕΥΤΙΚΑ μοντέλα: ακεραιότητα, κατώφλια, fail-closed, σειρά, audit, καμία εγγραφή
αρχείου. Τα ειδικά tests του face gate: tests/unit/test_face_gate.py."""
import builtins
import dataclasses
import hashlib
import io
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image
from fastapi.testclient import TestClient
from pydantic import ValidationError

from ai_pipeline.vision.content_filter import (EnsembleFoodGate, FalconsaiNsfwFilter, FilterLoadError,
                                               check_transforms)
from app.core import audit
from app.db.models import AuditLog
from app.db.models.append_only import AppendOnlyError
from app.services.photo_pipeline import PhotoPipeline, PhotoRejected
from tests.fakes import FakeRecognizer
from tests.api.conftest import add_participant, build_app, login, make_settings
from tests.api.photos import face_model_dir, fake_face_gate, jpeg

REV = "a" * 40
BACKEND = Path(__file__).resolve().parents[2]
PREPROCESS = {"resize_shorter_side": 256, "center_crop": 224, "interpolation": "bicubic",
              "mean": [0.1, 0.2, 0.3], "std": [0.4, 0.5, 0.6]}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def snapshot(path, weights=b"weights", revision=REV):
    path.mkdir()
    (path / "model.safetensors").write_bytes(weights)
    (path / "REVISION.txt").write_text(revision + "\n", encoding="utf-8")
    return path


@pytest.fixture
def files(tmp_path):
    (tmp_path / "eff.onnx").write_bytes(b"onnx")
    meta = {"food_index": 0, "server": {
        "file": "eff.onnx", "sha256": sha(b"onnx"), "threshold": 0.5, "preprocess": PREPROCESS,
        "siglip_prompts_positive": ["p1", "p2"], "siglip_prompts_negative": ["n1"]}}
    (tmp_path / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    snapshot(tmp_path / "siglip")
    snapshot(tmp_path / "nsfw")
    face_model_dir(tmp_path / "face")
    return tmp_path


def nsfw(files, p=0.1, **kw):
    score = p if callable(p) else lambda image: p
    return FalconsaiNsfwFilter(files / "nsfw", **{"revision": REV, "sha256": sha(b"weights"), "threshold": 0.5,
                                                  "loader": lambda d: score, **kw})


def face(files, score=0.0, **kw):
    return fake_face_gate(files / "face", score, **kw)


def pipeline_of(nsfw_filter, food_gate, recognizer, face_gate):
    return PhotoPipeline(nsfw_filter, food_gate, recognizer, 1_048_576, 448, face_gate=face_gate)


def gate(files, eff=0.9, sig=0.9, **kw):
    return EnsembleFoodGate(files / "meta.json", files, files / "siglip", **{
        "metadata_sha256": sha((files / "meta.json").read_bytes()),
        "siglip_revision": REV, "siglip_sha256": sha(b"weights"),
        "eff_loader": lambda path, pre, idx: lambda image: eff,
        "siglip_loader": lambda d, pos, neg: lambda image: sig, **kw})


# ---------------------------------------------------------------- φόρτωση

@pytest.mark.parametrize("change, code", [({"revision": "b" * 40}, "revision_mismatch"),
                                          ({"sha256": "0" * 64}, "sha256_mismatch")])
def test_nsfw_pins(files, change, code):
    with pytest.raises(FilterLoadError, match=code):
        nsfw(files, **change)


@pytest.mark.parametrize("change, code", [({"siglip_revision": "b" * 40}, "revision_mismatch"),
                                          ({"siglip_sha256": "0" * 64}, "sha256_mismatch")])
def test_siglip_pins(files, change, code):
    with pytest.raises(FilterLoadError, match=code):
        gate(files, **change)


def test_metadata_pin(files):
    """Αλλαγή ΜΟΝΟ του κατωφλίου στο metadata (το ONNX μένει ίδιο): δεν φορτώνεται."""
    meta = files / "meta.json"
    pinned = sha(meta.read_bytes())
    gate(files, metadata_sha256=pinned)
    meta.write_text(meta.read_text(encoding="utf-8").replace('"threshold": 0.5', '"threshold": 0.1'), encoding="utf-8")
    with pytest.raises(FilterLoadError, match="metadata_sha256_mismatch"):
        gate(files, metadata_sha256=pinned)
    meta.unlink()
    with pytest.raises(FilterLoadError, match="metadata_missing"):
        EnsembleFoodGate(meta, files, files / "siglip", metadata_sha256=pinned, siglip_revision=REV,
                         siglip_sha256=sha(b"weights"))


def test_metadata_pin_default_matches_the_versioned_copy():
    from app.config import ROOT
    copy = ROOT / "docs" / "results" / "food_gate_v2" / "food_gate_metadata.json"
    assert sha(copy.read_bytes()) == make_settings().FOOD_GATE_METADATA_SHA256


@pytest.mark.parametrize("pin, value", [("FOOD_GATE_METADATA_SHA256", "0" * 64)])
def test_metadata_pin_override_only_in_development(pin, value):
    with pytest.raises(ValidationError, match=pin):
        make_settings(ENVIRONMENT="production", **{pin: value})
    assert make_settings(ENVIRONMENT="development", **{pin: value}).overridden_model_pins == [pin]


@pytest.mark.parametrize("size", [(448, 200), (200, 448), (448, 448), (448, 64)])
def test_non_square_images_are_accepted_with_the_same_size(files, size):
    """Ο server ελέγχει μόνο τη μεγαλύτερη πλευρά· το prepare() δεν κόβει και δεν αλλάζει αναλογία."""
    pipeline = pipeline_of(nsfw(files), gate(files), FakeRecognizer(), face(files))
    prepared = pipeline.prepare(jpeg(*size))
    with Image.open(io.BytesIO(prepared)) as img:
        assert img.size == size
    pipeline.screen(prepared)


@pytest.mark.parametrize("module", ["app", "ai_pipeline.vision.content_filter", "ai_pipeline.vision.face_gate"])
def test_onnxruntime_telemetry_is_off_before_import(module):
    """Σε νέα διεργασία, ακόμα κι αν το env λέει άλλο: κλειστή, και το onnxruntime δεν έχει φορτωθεί ακόμα."""
    code = (f"import os, sys, {module}\n"
            "print(os.environ['ORT_DISABLE_TELEMETRY'], 'onnxruntime' in sys.modules)")
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, check=True,
                         env={**os.environ, "ORT_DISABLE_TELEMETRY": "0"})
    assert out.stdout.split() == ["1", "False"]


def test_prepare_drops_all_metadata():
    exif = Image.Exif()
    exif[0x010E] = "exif-marker"
    src = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 90, 30)).save(src, format="JPEG", exif=exif, comment=b"comment-marker",
                                                    icc_profile=b"icc-marker", xmp=b"xmp-marker")
    markers = (b"exif-marker", b"comment-marker", b"icc-marker", b"xmp-marker")
    assert all(m in src.getvalue() for m in markers)
    out = PhotoPipeline(None, None, None, 1_048_576, 448).prepare(src.getvalue())
    assert not any(m in out for m in markers)


def test_missing_or_changed_files(files):
    (files / "eff.onnx").write_bytes(b"changed")
    with pytest.raises(FilterLoadError, match="sha256_mismatch"):
        gate(files)
    (files / "eff.onnx").unlink()
    with pytest.raises(FilterLoadError, match="file_missing"):
        gate(files)
    (files / "nsfw" / "REVISION.txt").unlink()
    with pytest.raises(FilterLoadError, match="revision_missing"):
        nsfw(files)


def test_loaders_get_metadata_values_in_order(files):
    seen = {}

    def eff_loader(path, preprocess, food_index):
        seen["eff"] = (path.name, preprocess, food_index)
        return lambda image: 0.9

    def siglip_loader(model_dir, positive, negative):
        seen["sig"] = (positive, negative)
        return lambda image: 0.9
    gate(files, eff_loader=eff_loader, siglip_loader=siglip_loader)
    assert seen == {"eff": ("eff.onnx", PREPROCESS, 0), "sig": (["p1", "p2"], ["n1"])}


@pytest.mark.parametrize("field, value", [
    ("resize_size", [255]), ("crop_size", [225]), ("interpolation", SimpleNamespace(value="bilinear")),
    ("mean", [0, 0, 0]), ("std", [1, 1, 1]), ("antialias", False)])
def test_transforms_must_match_metadata(field, value):
    good = dict(resize_size=[256], crop_size=[224], interpolation=SimpleNamespace(value="bicubic"),
                mean=[0.1, 0.2, 0.3], std=[0.4, 0.5, 0.6], antialias=True)
    check_transforms(SimpleNamespace(**good), PREPROCESS)
    with pytest.raises(FilterLoadError, match="preprocess_mismatch"):
        check_transforms(SimpleNamespace(**{**good, field: value}), PREPROCESS)


def test_pins_can_change_only_in_development():
    for environment in ("test", "production"):
        with pytest.raises(ValidationError, match="SIGLIP_REVISION"):
            make_settings(ENVIRONMENT=environment, SIGLIP_REVISION=REV)
    assert make_settings(ENVIRONMENT="development", SIGLIP_REVISION=REV).overridden_model_pins == ["SIGLIP_REVISION"]
    assert make_settings().overridden_model_pins == []
    with pytest.raises(ValidationError):
        make_settings(ENVIRONMENT="development", NSFW_SHA256="")


def test_wrong_sha_at_startup_gives_503(files, caplog):
    """Σωστό revision, λάθος sha256: η εφαρμογή ξεκινά, η φωτογραφία δίνει 503 και δεν μετρά ως απόρριψη."""
    app = build_app(ENVIRONMENT="development", PHOTO_CONTENT_FILTER="real",
                    NSFW_DIR=files / "nsfw", NSFW_REVISION=REV)
    app.state.photo_pipeline = dataclasses.replace(app.state.photo_pipeline, recognizer=FakeRecognizer())
    assert app.state.photo_pipeline.components == {"nsfw": "missing", "face": "missing", "food_gate": "missing",
                                                   "recognizer": "real"}
    with TestClient(app) as client:
        headers = login(client, add_participant(app)[1])
        r = client.post("/api/v1/meals/photo", content=jpeg(), headers={**headers, "Content-Type": "image/jpeg"})
    assert r.status_code == 503 and r.json() == {"photo_unavailable": True}
    logged = {rec.getMessage(): rec.fields for rec in caplog.records if hasattr(rec, "fields")}
    assert logged["photo_content_filter_load_failed"]["reason"] == "sha256_mismatch"
    assert logged["photo_model_pins_overridden"]["pins"] == ["NSFW_REVISION"]
    with app.state.sessionmaker() as s:
        assert s.query(AuditLog).filter_by(event="photo_rejected").count() == 0


# ---------------------------------------------------------------- κατώφλια και σφάλματα

def test_score_equal_to_threshold(files):
    assert gate(files, eff=0.75, sig=0.25).evaluate(jpeg()).allowed is True          # s_ens = κατώφλι: περνά
    assert gate(files, eff=0.75, sig=0.2499).evaluate(jpeg()).allowed is False       # στρογγυλεύει στο 0.5, δεν περνά
    assert nsfw(files, 0.5).evaluate(jpeg()).allowed is False                        # P(nsfw) = κατώφλι: απόρριψη
    assert nsfw(files, 0.4999).evaluate(jpeg()).allowed is True


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.5, 1.5])
def test_invalid_score_is_rejected(files, bad):
    cases = [(pipeline_of(nsfw(files, bad), gate(files), FakeRecognizer(), face(files)), "nsfw_error"),
             (pipeline_of(nsfw(files), gate(files, eff=bad), FakeRecognizer(), face(files)), "food_gate_error")]
    if not math.isfinite(bad):                    # cls/obj εκτός [0, 1] κόβονται όπως στο OpenCV (test_face_gate.py)
        cases.append((pipeline_of(nsfw(files), gate(files), FakeRecognizer(), face(files, bad)), "face_error"))
    for pipeline, reason in cases:
        with pytest.raises(PhotoRejected) as e:
            pipeline.screen(jpeg())
        assert e.value.reason == reason


# ---------------------------------------------------------------- API: σειρά, ίδιο 422, audit

def _boom(image):
    raise RuntimeError("model crashed")


@pytest.mark.parametrize("p_nsfw, p_face, food, stage, reason, scores, calls", [
    (0.91234, 0.0, 0.9, "nsfw", "nsfw", {"p_nsfw": 0.912}, ["nsfw"]),
    (_boom, 0.0, 0.9, "nsfw", "nsfw_error", {}, ["nsfw"]),
    (0.1, 0.91234, 0.9, "face", "face", {"p_nsfw": 0.1, "face_max": 0.912}, ["nsfw", "face", "face"]),
    (0.1, _boom, 0.9, "face", "face_error", {"p_nsfw": 0.1}, ["nsfw", "face"]),
    (0.1, 0.0, 0.12345, "food_gate", "food_gate",
     {"p_nsfw": 0.1, "face_max": 0.0, "s_eff": 0.123, "s_sig": 0.123, "s_ens": 0.123},
     ["nsfw", "face", "face", "food_gate"]),
    (0.1, 0.0, 0.9, None, None, None, ["nsfw", "face", "face", "food_gate", "recognizer"]),
])
def test_order_same_422_and_audit(files, p_nsfw, p_face, food, stage, reason, scores, calls):
    """Σειρά NSFW → face (δύο κλίμακες: δύο κλήσεις) → food gate → αναγνώριση· ίδιο 422 για κάθε λόγο."""
    seen = []

    class Recognizer(FakeRecognizer):
        def recognize(self, data):
            seen.append("recognizer")
            return super().recognize(data)

    def score_nsfw(image):
        seen.append("nsfw")
        return p_nsfw(image) if callable(p_nsfw) else p_nsfw

    def score_face(x):
        seen.append("face")
        return p_face(x) if callable(p_face) else p_face

    def eff_loader(path, preprocess, food_index):
        def score(image):
            seen.append("food_gate")
            return food
        return score
    app = build_app(fake_photo=True)
    app.state.photo_pipeline = pipeline_of(nsfw(files, score_nsfw), gate(files, sig=food, eff_loader=eff_loader),
                                           Recognizer(), face(files, score_face))
    participant, key = add_participant(app)
    with TestClient(app) as client:
        r = client.post("/api/v1/meals/photo", content=jpeg(),
                        headers={**login(client, key), "Content-Type": "image/jpeg"})
    assert seen == calls
    with app.state.sessionmaker() as s:
        screened = s.query(AuditLog).filter_by(event="screening_rejected").all()
        if stage is None:
            assert r.status_code == 200 and screened == []
            assert not {"p_nsfw", "s_eff", "s_sig", "s_ens"} & set(r.text.split('"'))
            return
        assert (r.status_code, r.content) == (422, b'{"rejected":true}')
        row, rejected = screened[0], s.query(AuditLog).filter_by(event="photo_rejected").one()
        assert len(screened) == 1 and row.participant_id is None
        assert str(participant.id) not in json.dumps(row.payload)
        assert set(row.payload) == {"analysis_id", "stage", "reason", "scores", "models", "stored_bytes"}
        assert (row.payload["stage"], row.payload["reason"], row.payload["scores"]) == (stage, reason, scores)
        assert rejected.payload == {"reason": "content", "stored_bytes": 0}
        assert row.id < 0 < rejected.id                                              # όχι διαδοχικά id
        assert (row.ts.hour, row.ts.minute, row.ts.second, row.ts.microsecond) == (0, 0, 0, 0)


def test_unlinked_rows_have_day_only_random_id_and_stay_append_only():
    app = build_app()
    now = datetime(2026, 11, 29, 1, 30, 15, 123456, tzinfo=timezone(timedelta(hours=2)))     # 28/11 23:30 UTC
    with app.state.sessionmaker() as s:
        first = audit.record(s, "test_event")
        s.flush()
        rows = [audit.record_unlinked(s, "test_unlinked", now, n=n) for n in range(20)]
        s.flush()
        second = audit.record(s, "test_event")
        s.commit()
        ids = [r.id for r in rows]
        assert second.id == first.id + 1                     # κανένα κενό στα κανονικά id
        assert all(-2**63 < i < 0 for i in ids) and len(set(ids)) == 20 and ids not in (sorted(ids), sorted(ids)[::-1])
        assert {r.ts.replace(tzinfo=None) for r in rows} == {datetime(2026, 11, 28)}
        assert all(r.participant_id is None for r in rows)
        with pytest.raises(ValueError):
            audit.record_unlinked(s, "test_unlinked", now, image="x")                # ίδιος έλεγχος payload
        rows[0].event = "changed"
        with pytest.raises(AppendOnlyError):
            s.flush()
        s.rollback()
    app.state.engine.dispose()


# ---------------------------------------------------------------- καμία εγγραφή αρχείου (R4)

def test_no_file_is_opened_for_writing(files, tmp_path, monkeypatch):
    pipeline = pipeline_of(nsfw(files), gate(files), FakeRecognizer(), face(files))
    private = tmp_path / "tmp"
    private.mkdir()
    monkeypatch.setenv("TMPDIR", str(private))
    real_open, real_os_open = builtins.open, os.open

    def guarded(file, mode="r", *args, **kwargs):
        assert not set(mode) & set("wax+"), f"file opened for writing: {file}"
        return real_open(file, mode, *args, **kwargs)

    def guarded_os(path, flags, *args, **kwargs):
        assert not flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT), f"file opened for writing: {path}"
        return real_os_open(path, flags, *args, **kwargs)
    raw = jpeg()
    with monkeypatch.context() as m:
        m.setattr(builtins, "open", guarded)
        m.setattr(io, "open", guarded)
        m.setattr(os, "open", guarded_os)
        prepared = pipeline.prepare(raw)
        pipeline.screen(prepared)
        pipeline.recognize(prepared)
    assert list(private.iterdir()) == []
