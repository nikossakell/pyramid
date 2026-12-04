# Rule 8 -- content safety

> Status: reflects the code on 4 December 2026. All thresholds are **DRAFT (R7)**. Rationale and measurements:
> `docs/decisions/2026-11-28_food_gate_integration.txt` (food gates, NSFW) and
> `docs/decisions/2026-12-01_face_gate.txt` (face gate). Overview in Greek: `docs/project_structure_ai.md` §3–§4.

Filters stand between the camera and OliveGemma. The browser filters only **reject**, so that unsuitable photos never
leave the device. The server repeats every check, so that the API cannot be bypassed. Every server rejection returns
the same `422 {"rejected": true}`; the reason goes to the audit log only.

## Order

```text
Browser:  frozen frame → centre square ≤ 448 px → face gate → food gate #1 → JPEG → upload
Server:   prepare() → NSFW → face gate → food gate #2 → OliveGemma
```

## In the browser (`frontend/src/ml/`)

| Gate | Model | Rule | Threshold source |
|---|---|---|---|
| Face gate (runs first) | YuNet 2026may (ONNX, onnxruntime-web/WASM), same two scales and decoding as the server; second scale resized with a port of Pillow's bilinear filter (identical pixels) | max face score ≥ 0.75 → not sent; message «Φωτογράφισε μόνο το πιάτο, χωρίς πρόσωπα»; does not count towards the suspension limit | `backend/ai_pipeline/vision/face_gate_params.json`, shared with the server; model sha256 from the same file (`faceGate.ts`) |
| Food gate #1 | MobileNetV3-Small (ONNX, onnxruntime-web/WASM) | P(food) < 0.20 → not sent | `food_gate_metadata.json`, pinned by sha256 (`foodGatePin.ts`) |

Model files are downloaded from our own server only, checked by sha256, and cached by the service worker. Any
integrity or runtime failure makes the photo **unavailable** (fail-closed); a network failure is retried on the next
tap.

## On the server (`backend/ai_pipeline/vision/`)

| Gate | Model | Rule (reject if) | Where the threshold lives |
|---|---|---|---|
| NSFW | Falconsai/nsfw_image_detection (ViT) | P(nsfw) ≥ 0.5 | `NSFW_THRESHOLD` (**not measured**) |
| Face gate | YuNet 2026may, two scales (as received, and longest side 160 px) | max score over all priors ≥ 0.75 | `FACE_THRESHOLD` in `app/config.py`, default from `face_gate_params.json` (Stage Δ rule) |
| Food gate #2 | EfficientNet-B0 (ONNX) + SigLIP, averaged | (P_eff + s_sig) / 2 < 0.5398 | `food_gate_metadata.json` only (not a setting) |

- Models are pinned (revision and/or sha256 in `backend/app/config.py`, `MODEL_PINS`). A mismatch at start-up leaves
  the photo path unavailable (`503`); changing a pin outside `ENVIRONMENT=development` stops the application.
- Any exception, `NaN` or out-of-range score is a rejection, never a pass.
- Only images that pass all three reach OliveGemma.

## Audit

Two entries per rejection (`app/services/analysis_audit.py`):

- `screening_rejected`, **without** the child's code: stage (`nsfw`, `face`, `food_gate`), reason, the scores computed
  so far (3 decimals: `p_nsfw`, `face_max`, `s_eff`, `s_sig`, `s_ens`) and model versions. The face gate records only
  its maximum score: no coordinates, no number of faces.
- `photo_rejected`, with the child's code and `reason="content"` only, for the suspension counter (5 rejections in 24 h
  → photo suspended for 24 h, DRAFT).

## What has been measured

| Gate | Measurement | Result |
|---|---|---|
| Food gate #2 | external_v2, 1292 images | FAR upper bound 2.08% — **the ≤ 2% criterion is not met** (supervisor decision pending); FRR 14.24% |
| Face gate | external_v1 food (threshold selection), external_v2 (report) | v1 food 1.17%, v2 food 2.25% [1.26–3.68%] rejected as faces; combined FRR (face or food gate) 15.6% |
| Face gate | real faces | **Recall not measured** (no such images; supervisor decision pending) |
| NSFW | golden images only | **Not tested on positive examples**; threshold not tuned |

The external sets were built by removing images YuNet flagged, so face false-positive rates are probably optimistic.

## Tests

- `backend/tests/unit/test_content_filter.py`, `test_face_gate.py`, `test_yunet.py` — pins, thresholds, fail-closed,
  order, audit.
- `backend/tests/integration/test_photo_bypass.py` — posts straight to the API; NSFW → face → food gate → recognition,
  each rejection stops the chain.
- `backend/tests/integration/test_food_gate_golden.py`, `test_face_gate_golden.py`, `test_yunet_cv2_golden.py` — real
  models (marker `model`).
- `frontend/tests/foodGate.test.ts`, `faceGate.test.ts`, `yunet.test.ts`, `sw.test.ts` — browser side, including
  golden runs with onnxruntime-web (browser face gate vs server: 0/10 decision changes, identical 160-px pixels).

## Open

- Real-phone tests (Android/Chrome, iPhone/Safari).
- NSFW false positives in app conditions; alerting the researcher on repeated NSFW positives (paediatrician /
  supervisor decision; today the audit deliberately does not show which child had an NSFW positive).
- DPIA: what the face gate does not cover (profiles, small or dark faces, faces on screens, other identifiers).
