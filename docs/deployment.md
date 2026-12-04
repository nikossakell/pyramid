# Deployment on university infrastructure

> Status: outline. Not yet deployed. Open items before the pilot: `docs/project_structure_ai.md` §10.

## Prerequisites

- Ubuntu LTS host inside the university network, NVIDIA GPU + drivers, Docker
  with the container toolkit.
- DNS name and a certificate placed in `nginx/ssl/` (gitignored).
- The host must have **swap disabled** -- see `docs/ephemeral-processing.md`.

## Steps

1. `cp .env.example .env` and fill in every secret.
2. Model weights into `models/` (accepting the terms in
   `THIRD_PARTY_LICENSES.md`). `make models` is still a stub: follow
   `docs/project_structure_ai.md` §8.4. Then `scripts/sync_models.sh` for the
   in-browser models.
3. RAG (not used by the app yet): place the PDFs in `data/efsa_pdfs/`, then
   `scripts/ingest_rag_sources.py` (`make rag` calls a stub).
4. `make deploy`. **Known issue:** the container mounts `./backend/models` at
   `/app/models`, while the code defaults to `<repo>/models`; with
   `PHOTO_CONTENT_FILTER=real` the photo path returns 503 until this is aligned.
5. `make check-ephemeral` must pass before any participant is enrolled.

## Rollback

## Backups

Database only. There is nothing else to back up -- no photo ever reaches disk.
