"""
Αποκωδικοποίηση YuNet (ai_pipeline/vision/yunet.py) με συνθετικούς τανυστές γνωστής απάντησης.
Οι περιπτώσεις είναι κοινές με το frontend/tests/yunet.test.ts (tests/fixtures/yunet_decode_cases.json).
"""
import json
from pathlib import Path

import numpy as np
import pytest

from ai_pipeline.vision import yunet

CASES = json.loads((Path(__file__).parents[1] / "fixtures" / "yunet_decode_cases.json").read_text(encoding="utf-8"))
TOL = CASES["tolerance"]
BY_NAME = {c["name"]: c for c in CASES["decode"]}


def tensors(case: dict) -> dict[str, np.ndarray]:
    pad_w, pad_h = case["pad"]
    out = {}
    for s in yunet.STRIDES:
        n = (pad_w // s) * (pad_h // s)
        out[f"cls_{s}"] = np.zeros((1, n, 1), np.float32)
        out[f"obj_{s}"] = np.zeros((1, n, 1), np.float32)
        out[f"bbox_{s}"] = np.zeros((1, n, 4), np.float32)
    for hit in case["hits"]:
        s = hit["s"]
        idx = hit["r"] * (pad_w // s) + hit["c"]
        out[f"cls_{s}"][0, idx, 0] = hit["cls"]
        out[f"obj_{s}"][0, idx, 0] = hit["obj"]
        out[f"bbox_{s}"][0, idx] = hit["bbox"]
    return out


def run_decode(case: dict, outputs: dict, pad=None):
    pad_w, pad_h = pad or case["pad"]
    return yunet.decode(outputs, case["score_threshold"], pad_w=pad_w, pad_h=pad_h,
                        top_k=case.get("top_k", yunet.TOP_K))


@pytest.mark.parametrize("case", CASES["decode"], ids=lambda c: c["name"])
def test_decode_known_answer(case):
    got = run_decode(case, tensors(case))
    assert len(got) == len(case["expected"])
    for face, exp in zip(got, case["expected"], strict=True):
        for k in ("x", "y", "w", "h", "score"):
            assert getattr(face, k) == pytest.approx(exp[k], abs=TOL), k
    pad_w, pad_h = case["pad"]
    assert yunet.max_score(tensors(case), pad_w, pad_h) == pytest.approx(case["max_score"], abs=TOL)


@pytest.mark.parametrize("err", CASES["errors"]["cases"], ids=lambda c: c["name"])
def test_errors_fail_closed(err):
    base = BY_NAME[CASES["errors"]["base"]]
    outputs = tensors(base)
    if "drop" in err:
        del outputs[err["drop"]]
    if "truncate" in err:
        outputs[err["truncate"]] = outputs[err["truncate"]].reshape(-1)[:-1]
    if "set" in err:
        name, pos, value = err["set"]
        outputs[name].reshape(-1)[pos] = float(value)
    pad = err.get("pad", base["pad"])
    for fn in err["fns"]:
        with pytest.raises(ValueError):
            if fn == "decode":
                run_decode(base, outputs, pad)
            else:
                yunet.max_score(outputs, *pad)


def rgb_of(case: dict) -> np.ndarray:
    if "rgb_fill" in case:
        w, h, pixel = case["rgb_fill"]
        return np.tile(np.array(pixel, np.uint8), (h, w, 1))
    return np.array(case["rgb"], np.uint8)


def expected_tensor(case: dict) -> np.ndarray:
    x = np.zeros(case["expected_shape"], np.float32)
    if "rgb_fill" in case:
        w, h, pixel = case["rgb_fill"]
        x[0, :, :h, :w] = np.array(pixel[::-1], np.float32)[:, None, None]
    for c, y, col, v in case.get("expected_nonzero", []):
        x[0, c, y, col] = v
    return x


@pytest.mark.parametrize("case", CASES["make_input"], ids=lambda c: c["name"])
def test_make_input(case):
    x = yunet.make_input(rgb_of(case))
    assert x.dtype == np.float32
    np.testing.assert_array_equal(x, expected_tensor(case))


@pytest.mark.parametrize("case", CASES["make_input_errors"], ids=lambda c: c["name"])
def test_make_input_errors(case):
    with pytest.raises(ValueError):
        yunet.make_input(rgb_of(case), max_side=case["max_side"])


def test_make_input_rejects_non_uint8_and_grey():
    with pytest.raises(ValueError):
        yunet.make_input(np.zeros((4, 4, 3), np.float32))
    with pytest.raises(ValueError):
        yunet.make_input(np.zeros((4, 4), np.uint8))


def test_output_names_cover_model_outputs():
    assert yunet.OUTPUT_NAMES == ("cls_8", "cls_16", "cls_32", "obj_8", "obj_16", "obj_32",
                                  "bbox_8", "bbox_16", "bbox_32")
