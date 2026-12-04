# backend/models/ (old location)

This directory keeps the folder layout (`.gitkeep`). **The backend application
does not read model weights from here.** The only user is the `llm` service of
`docker-compose.yml` (llama.cpp), which expects
`backend/models/krikri-8b-instruct-q4_k_m.gguf` mounted at `/models`. The defaults in `backend/app/config.py` point
to `models/` at the repository root (gitignored):

```
models/
├── food_gate_browser/              MobileNetV3-Small ONNX + food_gate_metadata.json (browser, via scripts/sync_models.sh)
├── food_gate_server/               EfficientNet-B0 ONNX + food_gate_metadata.json
├── siglip-base-patch16-224/        SigLIP (food gate #2), REVISION.txt, model.safetensors.sha256
├── nsfw_image_detection/           Falconsai NSFW, REVISION.txt, model.safetensors.sha256
├── face_gate/                      YuNet face_detection_yunet_2026may.onnx, REVISION.txt, .sha256, LICENSE
└── olivegemma-3b/                  OliveGemma-3B (dish recognition), REVISION.txt
```

Krikri runs in a separate local LLM server, reached through `LLM_BASE_URL` /
`LLM_MODEL`: llama.cpp in Docker (the `.gguf` above), or Ollama in development
(`pyramid-krikri`, `docs/results/krikri_v2/Modelfile`). The e5 embeddings for RAG
are in the Hugging Face cache.

`make models` (`scripts/download_models.py`) is still a stub. How to obtain each
model and check its pin: `docs/project_structure_ai.md` §4.1 and §8.4.

**Docker (open):** `docker-compose.yml` mounts `./backend/models` at
`/app/models`, while the defaults point to `<repo>/models`. With
`PHOTO_CONTENT_FILTER=real` the photo path therefore returns 503 inside the
container until the paths are aligned (`docs/project_structure_ai.md` §10).

Terms of use for each model: `THIRD_PARTY_LICENSES.md`.
