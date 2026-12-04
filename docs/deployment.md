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
   `THIRD_PARTY_LICENSES.md`): `make models FOOD_GATE_FROM=<dir>` downloads the
   public models at their pins, checks every sha256 and copies the private food
   gate. The containers mount `./models` read-only at `/models`, where the code's
   defaults point (no `*_DIR` variable needed). The Krikri `.gguf` goes to
   `models/krikri-8b-instruct-q4_k_m.gguf` by hand.
3. RAG (not used by the app yet): place the PDFs in `data/efsa_pdfs/`, then
   `make rag`.
4. `make deploy` (runs `make build-frontend`, which first runs
   `scripts/sync_models.sh` for the in-browser models), then `make seed` with the
   production `DATABASE_URL` to load the food tables.
5. `make check-ephemeral` must pass before any participant is enrolled.

## Rollback

## Backups

Database only. There is nothing else to back up -- no photo ever reaches disk.
