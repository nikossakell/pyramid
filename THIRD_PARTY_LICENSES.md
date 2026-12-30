# Third-party licences and terms

The MIT licence in `LICENSE` covers only the code written in this repository.
Everything listed below is used under its own terms. Model weights and datasets
are **not** committed here; they are placed in `models/` on the machine that runs
the system (`make models` is still a stub — see `docs/project_structure_ai.md`
§8.4), and acceptance of the terms below is a precondition for running it.

Updated 4 December 2026 from the code and the local model folders. Licences of
the Python and npm packages were read from the installed package metadata.

## Models

| Component | Role in PYRAMID | Licence / terms | Notes |
|---|---|---|---|
| OliveGemma-3B (`JamesZar/OliveGemma-3B`) | Dish recognition from photos (server) | Gemma Terms of Use + Gemma Prohibited Use Policy | Derived from Gemma; use and any redistribution stay bound by the Gemma Terms. Output is a suggestion the child confirms. |
| Llama-Krikri-8B-Instruct (Q4_K_M) | Rewording of feedback messages (optional) | Llama 3.1 Community License | Attribution ("Built with Llama") required; acceptable-use policy applies. Served locally by Ollama or llama.cpp. |
| multilingual-e5-large | RAG embeddings (not yet used by the app) | MIT | |
| Falconsai/nsfw_image_detection | Server-side NSFW filter | Apache-2.0 | |
| google/siglip-base-patch16-224 | Server food gate #2 (with EfficientNet-B0) | Apache-2.0 | |
| YuNet `face_detection_yunet_2026may.onnx` (OpenCV Zoo) | Face gate (server and browser) | MIT, Copyright (c) 2020 Shiqi Yu | `LICENSE` kept next to the model in `models/face_gate/`. |
| MobileNetV3-Small, EfficientNet-B0 (fine-tuned by us) | Food gate #1 (browser) and #2 (server) | torchvision code BSD-3-Clause; ImageNet-pretrained starting weights | Our fine-tuned weights are **not redistributed** (trained with Food-5K, research use only). |

## Datasets

| Dataset | Use | Terms |
|---|---|---|
| Food-5K (EPFL) | Food-gate training | Research use only. Not redistributed; not used commercially. |
| external_v1 / external_v2 (Open Images, MyFoodRepo, Wikimedia, grocery images) | Food-gate and face-gate evaluation | Per-image licence and author in each `manifest.csv`; kept outside the repository, research use only, not redistributed. |

## Software

| Component | Role | Licence |
|---|---|---|
| ONNX Runtime, onnxruntime-web | Inference (server, browser) | MIT |
| PyTorch / torchvision | Server inference (SigLIP, NSFW, OliveGemma), preprocessing | BSD-style (see package metadata) |
| Hugging Face transformers, sentence-transformers | Model loading, embeddings | Apache-2.0 |
| Pillow | Image decoding and re-encoding on the server | MIT-CMU (HPND) |
| Pillow 13.0.0 `src/libImaging/Resample.c` (bilinear resampling), ported to TypeScript | Second scale of the browser face gate (`pillowBilinear` in `frontend/src/ml/faceGate.ts`) | MIT-CMU; notice at the top of `faceGate.ts`, full text in `frontend/src/ml/LICENSE-Pillow.txt` (verbatim from the installed package) |
| ChromaDB | RAG vector store | Apache-2.0 |
| Ollama / llama.cpp | Local LLM server for Krikri | MIT |
| FastAPI, SQLAlchemy, Alembic, Pydantic | Backend | MIT |
| cryptography 51.0.1 | Fernet encryption of the console TOTP secrets (`STAFF_TOTP_KEY`) | Apache-2.0 OR BSD-3-Clause |
| pyotp 2.12.5 | TOTP codes for the researcher console | MIT |
| segno 1.6.6 | QR code of the TOTP enrolment URI, printed once in the terminal by `scripts/staff.py` | BSD-3-Clause |
| PostgreSQL | Database | PostgreSQL Licence |
| Vue 3, Vue Router, Pinia, Vite | Frontend | MIT |
| Nginx | Reverse proxy | BSD-2-Clause |
| opencv-python, SciPy, Vitest, @napi-rs/canvas | **Development and tests only** (equivalence tests, confidence intervals, browser tests) | Apache-2.0, BSD-3-Clause, MIT, MIT |

## Reference data

| Source | Use | Terms |
|---|---|---|
| EFSA Dietary Reference Values and scientific opinions | `data/efsa_drv.csv`, `data/efsa_ul.csv`, RAG corpus | EFSA reuse policy; attribution required |
| ANSES-CIQUAL French food composition table 2025 (doi:10.57745/RDMHWY) | Primary nutrient source: `data/foods.csv`, `food_nutrients.csv` (built by `scripts/build_food_tables.py`) | Licence Ouverte / Open Licence v2.0 (Etalab 2.0): attribution required ("Source: Anses. 2025. Table de composition nutritionnelle des aliments Ciqual") |
| USDA FoodData Central (SR Legacy 2018-04; Foundation Foods 2026-04-30 recorded) | Household portion weights (`data/food_portions.csv`) and 7 foods Ciqual lacks | CC0 1.0 (public domain); cited |
| McCance and Widdowson's CoFID 2021 | 5 dishes/items neither Ciqual nor USDA has | Open Government Licence v3.0: attribution required ("Contains public sector information licensed under the Open Government Licence v3.0") |
| Εθνικός Διατροφικός Οδηγός για Βρέφη, Παιδιά και Εφήβους (Prolepsis / Υπουργείο Υγείας 2014) | Reference portions, Tables 22–25: `data/portion_group_defaults.csv` | Ministry of Health publication; cited with attribution |

Sources, versions, URLs and sha256 of every food-composition file: `data/sources.csv`.

## Obligations we carry

- Keep the "Built with Llama" notice in any user-facing about page, if Krikri is enabled.
- Pass the Gemma Terms and the Gemma Prohibited Use Policy on to anyone we give
  the model files or a derivative to.
- Keep the YuNet MIT notice with the model file, and the Pillow MIT-CMU notice
  with the bilinear port (`frontend/src/ml/faceGate.ts`, `frontend/src/ml/LICENSE-Pillow.txt`).
- Do not use Food-5K or the external evaluation sets outside research; do not
  redistribute them or the food-gate weights.
- Cite EFSA, NASEM, CDC and the Hellenic Health Foundation wherever their values
  are displayed or published.

## Partner logos

| File | Owner | Source | Terms |
|---|---|---|---|
| `frontend/public/partners/auth.webp` | Aristotle University of Thessaloniki | https://www.auth.gr/logo/ | University mark; used to identify the partner |
| `frontend/public/partners/uom.webp` | University of Macedonia | `University_of_Macedonia_logo.svg`, English Wikipedia | University mark; used to identify the partner (kept as is, decision of the research team, 2026-12-30) |
