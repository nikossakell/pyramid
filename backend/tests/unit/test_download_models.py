"""scripts/download_models.py without network: pins come from app/config.py, a download is checked before it replaces
the target, a wrong sha256 or revision fails, the food gate copy checks the pinned metadata."""
import hashlib
import importlib.util
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _load():
    spec = importlib.util.spec_from_file_location("download_models", ROOT / "scripts" / "download_models.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["download_models"] = module
    spec.loader.exec_module(module)
    return module


dm = _load()
WEIGHTS = b"fake weights"
WEIGHTS_SHA = hashlib.sha256(WEIGHTS).hexdigest()


def test_pins_are_the_app_settings():
    from app.config import Settings
    defaults = {n: f.default for n, f in Settings.model_fields.items()}
    assert dm.MODELS["siglip"].revision == defaults["SIGLIP_REVISION"]
    assert dm.MODELS["siglip"].sha256 == defaults["SIGLIP_SHA256"]
    assert dm.MODELS["nsfw"].sha256 == defaults["NSFW_SHA256"]
    assert (dm.MODELS["face"].revision, dm.MODELS["face"].sha256) == (defaults["FACE_REVISION"],
                                                                      defaults["FACE_MODEL_SHA256"])


def _fake(fetched: bytes, sha=WEIGHTS_SHA):
    def fetch(model, tmp):
        (tmp / model.weights).write_bytes(fetched)
    return dm.Model("fake", "fake_model", "a" * 40, "model.safetensors", sha, fetch)


def test_download_is_verified_and_writes_revision_and_sha(tmp_path):
    model = _fake(WEIGHTS)
    assert "downloaded" in dm.install(model, tmp_path, check_only=False, force=False)
    target = tmp_path / "fake_model"
    assert (target / "REVISION.txt").read_text().strip() == "a" * 40
    assert (target / "model.safetensors.sha256").read_text().split()[0] == WEIGHTS_SHA
    assert "present" in dm.install(model, tmp_path, check_only=False, force=False)      # verified: left alone
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".download-")]     # no leftovers


def test_wrong_download_never_replaces_the_target(tmp_path):
    good = _fake(WEIGHTS)
    dm.install(good, tmp_path, check_only=False, force=False)
    with pytest.raises(dm.ModelError, match="sha256"):
        dm.install(_fake(b"tampered"), tmp_path, check_only=False, force=True)
    assert (tmp_path / "fake_model" / "model.safetensors").read_bytes() == WEIGHTS


def test_check_mode_reports_and_never_downloads(tmp_path):
    def boom(model, tmp):
        raise AssertionError("must not download")
    model = replace(_fake(WEIGHTS), fetch=boom)
    with pytest.raises(dm.ModelError, match="REVISION"):
        dm.install(model, tmp_path, check_only=True, force=False)
    (tmp_path / "fake_model").mkdir()
    (tmp_path / "fake_model" / "REVISION.txt").write_text("b" * 40)
    with pytest.raises(dm.ModelError, match="pinned"):
        dm.install(model, tmp_path, check_only=True, force=False)


def test_food_gate_copy_needs_the_pinned_metadata(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    meta = json.loads(dm.FOOD_GATE_REFERENCE.read_text(encoding="utf-8"))
    meta["server"]["sha256"] = "0" * 64                                         # any change: other sha256
    (src / dm.METADATA).write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(dm.ModelError, match="sha256"):
        dm.install_food_gate(src, tmp_path / "models", check_only=False)
    (src / dm.METADATA).write_bytes(dm.FOOD_GATE_REFERENCE.read_bytes())         # right metadata, onnx missing
    with pytest.raises(dm.ModelError, match="not found"):
        dm.install_food_gate(src, tmp_path / "models", check_only=False)


def test_main_returns_1_when_something_fails(tmp_path, capsys):
    assert dm.main(["--models-dir", str(tmp_path), "--only", "face", "--check"]) == 1
    assert "face: FAILED" in capsys.readouterr().err
