#!/usr/bin/env python3
"""
scripts/download_models.py — put the photo models into models/ (repository root, gitignored) at their pins (`make models`).

Public models, downloaded at the revision pinned in backend/app/config.py and checked against the pinned sha256:
  siglip-base-patch16-224/   Hugging Face google/siglip-base-patch16-224   SIGLIP_REVISION / SIGLIP_SHA256
  nsfw_image_detection/      Hugging Face Falconsai/nsfw_image_detection   NSFW_REVISION / NSFW_SHA256
  face_gate/                 GitHub opencv/opencv_zoo models/face_detection_yunet/
                             FACE_REVISION / FACE_MODEL_SHA256 (backend/ai_pipeline/vision/face_gate_params.json)
  olivegemma-3b/             Hugging Face JamesZar/OliveGemma-3B at the documented revision (OLIVEGEMMA_REVISION
                             below; docs/project_structure_ai.md §4.1). Its weights have no sha256 pin: the script
                             prints the sha256 and, if OLIVEGEMMA_SHA256 is set in the environment, checks it. ~5.7 GB.
Each directory gets REVISION.txt (what the loaders check) and <weights>.sha256.

Private models (the food gate): not downloadable. `--food-gate-from DIR` copies them from DIR (any layout: the files are
found by name below DIR) into food_gate_server/ and food_gate_browser/: food_gate_metadata.json must have the pinned
FOOD_GATE_METADATA_SHA256 (and equal docs/results/food_gate_v2/food_gate_metadata.json), each .onnx the sha256 named in
the metadata.

A directory that already verifies is left alone (--force downloads again). Downloads go to a temporary directory
inside models/ and replace the target only after every check passed. Exit code 1 if anything failed.

Usage:
  python scripts/download_models.py [--only siglip nsfw face olivegemma food_gate] [--skip olivegemma]
                                    [--food-gate-from DIR] [--check] [--force] [--models-dir models]
  --check: verify what is in models/ and download nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402  (only the field defaults are read: no secrets needed)

PIN = {name: field.default for name, field in Settings.model_fields.items()}
FACE_PARAMS = json.loads((ROOT / "backend/ai_pipeline/vision/face_gate_params.json").read_text(encoding="utf-8"))
FOOD_GATE_REFERENCE = ROOT / "docs/results/food_gate_v2/food_gate_metadata.json"
OLIVEGEMMA_REPO = "JamesZar/OliveGemma-3B"
OLIVEGEMMA_REVISION = "254d03a329ca231f5c6ee5f907f0135341dfcfbf"      # docs/project_structure_ai.md §4.1 (reference)
HF_FILES = ["*.json", "model.safetensors", "spiece.model", "README.md", "*.png", "*.JPG"]
YUNET_PATH = "models/face_detection_yunet"
REVISION_FILE = "REVISION.txt"
METADATA = "food_gate_metadata.json"


class ModelError(Exception):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_file(path: Path, expected: Optional[str]) -> str:
    if not path.is_file():
        raise ModelError(f"missing {path.name}")
    got = sha256_file(path)
    if expected is not None and got != expected:
        raise ModelError(f"sha256 of {path.name} is {got}, pinned {expected}")
    return got


def check_revision(directory: Path, revision: str) -> None:
    try:
        found = (directory / REVISION_FILE).read_text(encoding="utf-8").strip()
    except OSError:
        raise ModelError(f"missing {REVISION_FILE}") from None
    if found != revision:
        raise ModelError(f"{REVISION_FILE} says {found}, pinned {revision}")


def write_pins(directory: Path, revision: str, weights: str, sha: str) -> None:
    (directory / REVISION_FILE).write_text(revision + "\n", encoding="utf-8")
    (directory / f"{weights}.sha256").write_text(f"{sha}  {weights}\n", encoding="utf-8")


@dataclass
class Model:
    name: str
    directory: str
    revision: str
    weights: str
    sha256: Optional[str]                         # None: no pin (OliveGemma), unless OLIVEGEMMA_SHA256 is set
    fetch: Callable[["Model", Path], None]        # downloads into a temporary directory

    def verify(self, directory: Path) -> str:
        check_revision(directory, self.revision)
        return check_file(directory / self.weights, self.sha256)


def fetch_hf(repo: str) -> Callable[[Model, Path], None]:
    def fetch(model: Model, tmp: Path) -> None:
        from huggingface_hub import snapshot_download          # in the backend dependencies (transformers)
        snapshot_download(repo_id=repo, revision=model.revision, local_dir=tmp, allow_patterns=HF_FILES)
        shutil.rmtree(tmp / ".cache", ignore_errors=True)       # huggingface_hub bookkeeping
    return fetch


def _get(url: str, dest: Path) -> None:
    with urllib.request.urlopen(url, timeout=120) as r, dest.open("wb") as f:   # noqa: S310 (fixed https URLs)
        shutil.copyfileobj(r, f)


def fetch_yunet(model: Model, tmp: Path) -> None:
    rev = model.revision
    _get(f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{rev}/{YUNET_PATH}/{model.weights}",
         tmp / model.weights)                                    # Git LFS object
    for name in ("LICENSE", "README.md"):
        _get(f"https://raw.githubusercontent.com/opencv/opencv_zoo/{rev}/{YUNET_PATH}/{name}", tmp / name)


MODELS = {
    "siglip": Model("siglip", "siglip-base-patch16-224", PIN["SIGLIP_REVISION"], "model.safetensors",
                    PIN["SIGLIP_SHA256"], fetch_hf("google/siglip-base-patch16-224")),
    "nsfw": Model("nsfw", "nsfw_image_detection", PIN["NSFW_REVISION"], "model.safetensors", PIN["NSFW_SHA256"],
                  fetch_hf("Falconsai/nsfw_image_detection")),
    "face": Model("face", "face_gate", FACE_PARAMS["revision"], FACE_PARAMS["model_file"], FACE_PARAMS["sha256"],
                  fetch_yunet),
    "olivegemma": Model("olivegemma", "olivegemma-3b", OLIVEGEMMA_REVISION, "model.safetensors",
                        (os.environ.get("OLIVEGEMMA_SHA256") or "").strip().lower() or None,
                        fetch_hf(OLIVEGEMMA_REPO)),
}


def install(model: Model, models_dir: Path, *, check_only: bool, force: bool) -> str:
    target = models_dir / model.directory
    if not force:
        try:
            return f"ok (present) sha256 {model.verify(target)}"
        except ModelError as e:
            if check_only:
                raise
            print(f"  {model.name}: {e}; downloading")
    elif check_only:
        return f"ok (present) sha256 {model.verify(target)}"
    models_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=models_dir, prefix=f".download-{model.directory}-") as t:
        tmp = Path(t)
        model.fetch(model, tmp)
        sha = check_file(tmp / model.weights, model.sha256)
        write_pins(tmp, model.revision, model.weights, sha)
        model.verify(tmp)
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(tmp), str(target))
        tmp.mkdir()                                              # TemporaryDirectory cleans up an empty directory
    return f"ok (downloaded) sha256 {sha}"


# ---------- food gate (private) ----------

def _find(source: Path, name: str) -> Path:
    hits = sorted(p for p in source.rglob(name) if p.is_file())
    if not hits:
        raise ModelError(f"{name} not found under {source}")
    return hits[0]


def verify_food_gate(directory: Path) -> dict:
    """directory = models/: food_gate_server/ and food_gate_browser/ with the pinned metadata and .onnx files."""
    out = {}
    for part, key in (("food_gate_server", "server"), ("food_gate_browser", "browser")):
        meta_path = directory / part / METADATA
        check_file(meta_path, PIN["FOOD_GATE_METADATA_SHA256"])
        meta = json.loads(meta_path.read_text(encoding="utf-8"))[key]
        out[part] = check_file(directory / part / meta["file"], meta["sha256"])
    return out


def install_food_gate(source: Optional[Path], models_dir: Path, *, check_only: bool) -> str:
    if source is None:
        verify_food_gate(models_dir)
        return "ok (present)"
    if check_only:
        raise ModelError("--check and --food-gate-from together: nothing to copy in check mode")
    meta_path = _find(source, METADATA)
    check_file(meta_path, PIN["FOOD_GATE_METADATA_SHA256"])
    if FOOD_GATE_REFERENCE.read_bytes() != meta_path.read_bytes():
        raise ModelError(f"{METADATA} differs from {FOOD_GATE_REFERENCE.relative_to(ROOT)}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    for part, key in (("food_gate_server", "server"), ("food_gate_browser", "browser")):
        onnx = _find(source, meta[key]["file"])
        check_file(onnx, meta[key]["sha256"])
        dest = models_dir / part
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(onnx, dest / onnx.name)
        shutil.copy2(meta_path, dest / METADATA)
    verify_food_gate(models_dir)
    return "ok (copied)"


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Download / verify the photo models in models/.")
    names = [*MODELS, "food_gate"]
    ap.add_argument("--only", nargs="+", choices=names)
    ap.add_argument("--skip", nargs="+", choices=names, default=[])
    ap.add_argument("--food-gate-from", type=Path, help="directory holding the private food gate files")
    ap.add_argument("--check", action="store_true", help="verify models/ only; download nothing")
    ap.add_argument("--force", action="store_true", help="download again even if the directory verifies")
    ap.add_argument("--models-dir", type=Path, default=ROOT / "models")
    args = ap.parse_args(argv)
    wanted = [n for n in (args.only or names) if n not in args.skip]
    failed = False
    for name in wanted:
        try:
            if name == "food_gate":
                result = install_food_gate(args.food_gate_from, args.models_dir, check_only=args.check)
            else:
                result = install(MODELS[name], args.models_dir, check_only=args.check, force=args.force)
            print(f"{name}: {result}")
        except ModelError as e:
            failed = True
            hint = " (private: run with --food-gate-from DIR)" if name == "food_gate" and not args.food_gate_from else ""
            print(f"{name}: FAILED: {e}{hint}", file=sys.stderr)
        except Exception as e:                                   # network, disk: report, go on with the others
            failed = True
            print(f"{name}: FAILED: {type(e).__name__}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
