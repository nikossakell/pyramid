"""
app/services/system_status.py — κατάσταση συστήματος για την κονσόλα του ερευνητή (A03). ΚΑΝΕΝΑ δεδομένο συμμετέχοντα.

photo_components: real | missing per component (nsfw, face, food_gate, recognizer). Μόνο εδώ και στο log εκκίνησης· τίποτα προς το παιδί.
versions: sha256 των CSV (data_versions του engine), sha256 του rag_sources.csv (μόνο ανάγνωση), εκδόσεις presenter /
          prompt, ονόματα μοντέλων από τις ρυθμίσεις (ή null).
services: db (SELECT 1), llm ("ok" μόνο αν το GET {LLM_BASE_URL}/models περιέχει το LLM_MODEL, με συνολικό όριο
          LLM_PROBE_TIMEOUT_SECONDS· "not_configured" αν λείπουν οι ρυθμίσεις· δεν δείχνει αν το μοντέλο είναι στη
          μνήμη), photo_pipeline (available | unavailable), last_card_job (από τον πίνακα job_runs).
Δεν επιστρέφει ποτέ URL, κλειδιά ή μηνύματα σφαλμάτων (μπορεί να περιέχουν διευθύνσεις): μόνο κλειστές τιμές.
"""
import urllib.parse
from pathlib import Path
from typing import Callable, Optional

from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ai_pipeline.presentation.krikri_presenter import PRESENTER_VERSION
from ai_pipeline.presentation.prompts import PROMPT_VERSION
from ai_pipeline.text.krikri_client import LLMError, OpenAICompatibleClient

from app.config import Settings
from app.core.clock import aware
from ai_pipeline.safety.risk_lexicon import default_risk_lexicon
from app.db.models import Food, JobRun
from app.services import alert_notifications
from app.services.card_service import last_card_job
from app.services.food_catalog import FoodCatalog, dataset_versions, sha256_file
from app.services.photo_pipeline import PhotoPipeline

LLM_PROBE_TIMEOUT_SECONDS = 2.0     # ΠΡΟΣΧΕΔΙΟ: η κονσόλα δεν περιμένει το μοντέλο
RAG_SOURCES_CSV = "rag_sources.csv"

LlmProbe = Callable[[str, str, float], bool]


def http_llm_probe(base_url: str, model: str, timeout_s: float) -> bool:
    """True μόνο αν το GET {base_url}/models περιέχει το model. Ίδιος κώδικας client με τον presenter (ίδιο συνολικό
    όριο χρόνου· τοπικός server: ποτέ μέσω proxy). Το Ollama γράφει «όνομα:latest» όταν δεν έχει δοθεί tag, άρα χωρίς
    tag δεκτό είναι και το «:latest»· κανένα άλλο tag."""
    if urllib.parse.urlparse(base_url).scheme not in ("http", "https"):
        return False
    wanted = {model} if ":" in model.rsplit("/", 1)[-1] else {model, f"{model}:latest"}
    try:
        return any(m in wanted for m in OpenAICompatibleClient(base_url, model, timeout_s=timeout_s).available_models())
    except LLMError:
        return False


def _db_status(db: Session) -> str:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return "unavailable"
    return "ok"


def _llm_status(settings: Settings, probe: LlmProbe) -> str:
    if not (settings.LLM_BASE_URL and settings.LLM_MODEL):
        return "not_configured"
    try:
        found = probe(settings.LLM_BASE_URL, settings.LLM_MODEL, LLM_PROBE_TIMEOUT_SECONDS)
        return "ok" if found else "unavailable"
    except Exception:
        return "unavailable"


def _photo_status(settings: Settings, pipeline: PhotoPipeline) -> str:
    return "available" if pipeline.available else "unavailable"


def _sha256_or_none(path: Path) -> Optional[str]:
    try:
        return sha256_file(path)
    except OSError:
        return None


def last_runs(db: Session) -> list[dict]:
    """Η πιο πρόσφατη εκτέλεση κάθε εργασίας (όνομα, ημέρα-στόχος, χρόνοι, κατάσταση, πλήθος)."""
    out = []
    for job in sorted(db.scalars(select(JobRun.job).distinct())):
        run = db.scalar(select(JobRun).where(JobRun.job == job).order_by(JobRun.started_at.desc(), JobRun.id.desc())
                        .limit(1))
        out.append({"job": job, "day": run.day, "run_at": aware(run.started_at), "finished_at": aware(run.finished_at),
                    "status": run.status, "count": run.count})
    return out


def system_status(db: Session, settings: Settings, catalog: Optional[FoodCatalog], pipeline: PhotoPipeline,
                  probe: LlmProbe = http_llm_probe, app_version: Optional[str] = None) -> dict:
    services = {"db": _db_status(db), "llm": _llm_status(settings, probe),
                "photo_pipeline": _photo_status(settings, pipeline), "last_card_job": None}
    if services["db"] == "ok":
        run = last_card_job(db)
        if run is not None:
            services["last_card_job"] = {"day": run.day, "run_at": aware(run.started_at),
                                         "finished_at": aware(run.finished_at), "status": run.status,
                                         "drops": run.count}
    jobs, email = [], None
    if services["db"] == "ok":
        jobs = last_runs(db)
        email = {"enabled": settings.ALERT_EMAIL_ENABLED, **alert_notifications.outbox_problems(db)}
    lexicon = default_risk_lexicon()
    return {
        "jobs": jobs,                                          # η τελευταία εκτέλεση κάθε εργασίας (job_runs)
        "alert_email": email,                                  # outbox: εκκρεμή / σε επανάληψη / αποτυχημένα
        "risk": {"auto_alerts_enabled": settings.RISK_AUTO_ALERTS_ENABLED, "lexicon_version": lexicon.version,
                 "medium_threshold": settings.RISK_MEDIUM_THRESHOLD,
                 "medium_window_days": settings.RISK_MEDIUM_WINDOW_DAYS},
        "photo_components": dict(pipeline.components),      # real | missing per component
        "versions": {
            "app": app_version,
            "data_versions": dict(catalog.versions) if catalog is not None else {},
            "rag_sources_sha256": _sha256_or_none(settings.DATA_DIR / RAG_SOURCES_CSV),
            "prompt_version": PROMPT_VERSION,
            "presenter_version": PRESENTER_VERSION,
            "models": {"llm": settings.LLM_MODEL, **pipeline.versions},
        },
        "services": services,
        # Food tables (migration 005): rows in foods, loggable foods in the catalog, and what make seed loaded.
        "foods": {"rows": int(db.scalar(select(func.count()).select_from(Food)) or 0),
                  "loggable": len(catalog.foods) if catalog is not None else 0,
                  "excluded": len(catalog.excluded) if catalog is not None else 0},
        "dataset_versions": dataset_versions(db),
    }
