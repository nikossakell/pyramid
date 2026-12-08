"""
app/services/diagnostics.py — διαγνωστικά για την ανάπτυξη (DIAGNOSTICS=true, ποτέ σε production).

Τι λειτουργεί και σε ποιο βαθμό: βάση, τρόφιμα, φωτογραφία ανά component (NSFW, face, food gate, recognizer), LLM.
Επίσης: ποιες ρυθμίσεις του .env παρακάμπτονται από μεταβλητές περιβάλλοντος (κλασικό πρόβλημα: ένα shell με
exported παλιές τιμές· το pydantic-settings δίνει προτεραιότητα στο περιβάλλον). Μόνο ονόματα, ποτέ τιμές (μυστικά).
"""
import os
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values
from sqlalchemy.orm import Session

from app.config import ROOT, Settings
from app.services.food_catalog import FoodCatalog
from app.services.photo_pipeline import PhotoPipeline
from app.services.system_status import LlmProbe, _db_status, _llm_status


def env_overrides(settings: Settings, env_file: Path = ROOT / ".env") -> list[str]:
    """Ονόματα ρυθμίσεων που έχουν άλλη τιμή στο περιβάλλον από ό,τι στο .env (το περιβάλλον κερδίζει)."""
    try:
        file_values = dotenv_values(env_file)
    except OSError:
        return []
    names = type(settings).model_fields
    return sorted(k for k, v in file_values.items()
                  if k in names and k in os.environ and v is not None and os.environ[k] != v)


def photo_section(settings: Settings, pipeline: PhotoPipeline) -> dict:
    rec = pipeline.recognizer
    return {
        "available": pipeline.available,
        "unavailable_reasons": pipeline.unavailable_reasons,
        "content_filter": settings.PHOTO_CONTENT_FILTER,
        "recognizer_mode": settings.PHOTO_RECOGNIZER,
        "recognizer_fallback": pipeline.recognizer_fallback,
        "components": pipeline.components,
        "recognizer_ready": pipeline.recognizer_ready,
        # OliveGemma φορτώνει στο πρώτο αίτημα (OLIVEGEMMA_PRELOAD=false): ready=true + loaded=false = δεν δοκιμάστηκε
        "recognizer_loaded": getattr(rec, "loaded", rec is not None),
        "recognizer_model": getattr(rec, "version", None),
    }


def diagnostics(db: Session, settings: Settings, catalog: Optional[FoodCatalog], pipeline: PhotoPipeline,
                probe: LlmProbe, ask_service=None) -> dict:
    return {
        "environment": settings.ENVIRONMENT,
        "env_overrides": env_overrides(settings),
        "database": _db_status(db),
        "foods": len(catalog.foods) if catalog is not None else 0,
        "photo": photo_section(settings, pipeline),
        "llm": {"status": _llm_status(settings, probe), "model": settings.LLM_MODEL,
                "timeout_s": settings.PRESENTER_TIMEOUT_SECONDS},
        "ask": ask_section(settings, ask_service),
    }


def ask_section(settings: Settings, ask_service) -> dict:
    """Βοηθός: disabled | not_loaded (φορτώνει στο 1ο αίτημα) | ready | failed (+ λόγος)."""
    if ask_service is None:
        return {"state": "disabled"}
    return {"state": ask_service.state, "failure": ask_service.failure, "allow_draft": settings.RAG_ALLOW_DRAFT,
            "index_present": (settings.RAG_DB_DIR / "index_manifest.json").is_file(),
            "min_similarity": settings.ASK_MIN_SIMILARITY, "max_per_day": settings.ASK_MAX_PER_DAY}
