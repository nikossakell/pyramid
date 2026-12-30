"""
app/main.py — FastAPI: create_app() και το `app` για το uvicorn.

Το `app` δημιουργείται τεμπέλικα (PEP 562): `uvicorn app.main:app` το ζητά και τότε διαβάζονται οι ρυθμίσεις,
ενώ τα tests εισάγουν το create_app χωρίς να χρειάζονται μεταβλητές περιβάλλοντος.
Swagger UI (/docs) και /openapi.json μόνο εκτός production (API_DOCS· βλ. app/api/docs.py).

Foods come from the database (app/services/food_catalog.py, CatalogStore): the app starts with empty food tables,
and then /health reports foods: empty and text, search and photo return 503 foods_unavailable (no built-in list).
"""
import logging
from datetime import timedelta
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ai_pipeline.presentation.krikri_presenter import KrikriPresenter
from ai_pipeline.text.krikri_client import OpenAICompatibleClient
from rule_engine.data_loader import load_reference_values

from app.api import admin, ask, auth, cards, days, diagnostics, feedback, foods, game, health, me, meals
from app.api.docs import APP_VERSION, DESCRIPTION, SWAGGER_UI_PARAMETERS, TAGS, install_openapi
from app.config import Settings, get_settings
from app.core.clock import utcnow
from app.core.exceptions import install_exception_handlers
from app.core.logging import install_access_log, setup_logging
from app.db.session import make_engine, make_sessionmaker
from app.services.auth_service import LoginLimiter
from app.services.staff_service import UsedMfaTokens
from app.services.food_catalog import CatalogStore, reference_files
from app.services.photo_pipeline import build_photo_pipeline
from app.services.ask_service import AskService, AskUnavailable
from app.services.diagnostics import env_overrides
from app.services.system_status import http_llm_probe

API_PREFIX = "/api/v1"
STARTUP_LOGGER = "pyramid.startup"


class StartupError(RuntimeError):
    pass


def build_presenter(settings: Settings) -> KrikriPresenter:
    """Krikri μόνο αν έχουν οριστεί LLM_BASE_URL και LLM_MODEL· αλλιώς μόνο σταθερά κείμενα (Απόφαση 2 του 4.2).
    PRESENTER_MODE=approved (προεπιλογή): κανένα μοντέλο, μόνο κείμενα που ενέκρινε ο γιατρός."""
    client = None
    if settings.PRESENTER_MODE == "live" and settings.LLM_BASE_URL and settings.LLM_MODEL:
        client = OpenAICompatibleClient(settings.LLM_BASE_URL, settings.LLM_MODEL,
                                        timeout_s=settings.PRESENTER_TIMEOUT_SECONDS)
    return KrikriPresenter(client=client, mode=settings.PRESENTER_MODE)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.LOG_LEVEL)
    references = reference_files(settings)
    references.display_codes()                  # the reference CSV files must be valid at start-up
    docs = settings.docs_enabled
    app = FastAPI(title="PYRAMID API", version=APP_VERSION, description=DESCRIPTION, openapi_tags=TAGS,
                  docs_url="/docs" if docs else None, redoc_url=None, openapi_url="/openapi.json" if docs else None,
                  swagger_ui_parameters=SWAGGER_UI_PARAMETERS)

    engine = make_engine(settings.DATABASE_URL.get_secret_value())
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.clock = utcnow
    app.state.catalog_store = CatalogStore(app.state.sessionmaker, references)
    app.state.references = load_reference_values(settings.DATA_DIR / "efsa_drv.csv")
    app.state.presenter = build_presenter(settings)
    app.state.photo_pipeline = build_photo_pipeline(settings)
    recognizer = app.state.photo_pipeline.recognizer
    if hasattr(recognizer, "set_foods"):        # OliveGemma: label map and foods follow the current catalog
        app.state.catalog_store.on_reload.append(lambda c: recognizer.set_foods(c.label_map, c.foods))
    startup = logging.getLogger(STARTUP_LOGGER)
    pipeline = app.state.photo_pipeline
    # WARNING μόνο όταν κάτι ρυθμισμένο απέτυχε (π.χ. PHOTO_CONTENT_FILTER=real χωρίς φορτωμένα gates)· «none» = επιλογή
    photo_failed = not pipeline.available and (settings.PHOTO_CONTENT_FILTER != "none" or settings.PHOTO_RECOGNIZER != "none")
    startup.log(logging.WARNING if photo_failed else logging.INFO,    # which component is real / missing (A03 too)
                "photo_pipeline", extra={"fields": {**pipeline.components, "available": pipeline.available,
                                                    "recognizer_mode": settings.PHOTO_RECOGNIZER,
                                                    "recognizer_fallback": pipeline.recognizer_fallback,
                                                    "unavailable_reasons": pipeline.unavailable_reasons}})
    startup.info("llm_presenter", extra={"fields": {"configured": bool(settings.LLM_BASE_URL and settings.LLM_MODEL),
                                                    "model": settings.LLM_MODEL,
                                                    "mode": settings.PRESENTER_MODE,
                                                    "timeout_s": settings.PRESENTER_TIMEOUT_SECONDS}})
    if settings.diagnostics_enabled:
        startup.warning("diagnostics_enabled", extra={"fields": {"effect": "per-stage details in API responses"}})
    app.state.ask_service = AskService(settings)
    if settings.ASK_ENABLED and settings.RAG_PRELOAD:
        try:
            app.state.ask_service.load()
        except AskUnavailable:                  # ήδη WARNING στο log· το /ask δίνει 503
            pass
    startup.log(logging.INFO, "ask", extra={"fields": {"enabled": settings.ASK_ENABLED,
                                                      "allow_draft": settings.RAG_ALLOW_DRAFT,
                                                      "state": app.state.ask_service.state}})
    app.state.llm_probe = http_llm_probe        # έλεγχος του LLM για το /admin/system-status (τα tests το αλλάζουν)
    app.state.used_mfa_tokens = UsedMfaTokens()
    app.state.login_limiter = LoginLimiter(settings.LOGIN_MAX_FAILURES, timedelta(minutes=settings.LOGIN_WINDOW_MINUTES))

    if settings.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                           allow_methods=["GET", "POST", "PATCH", "DELETE"],
                           allow_headers=["Authorization", "Content-Type"],
                           expose_headers=["Retry-After", "X-Total-Count"])
    install_access_log(app)
    install_exception_handlers(app)

    for module in (health, auth, me, foods, meals, days, feedback, cards, game, ask, admin):
        app.include_router(module.router, prefix=API_PREFIX)
    if settings.diagnostics_enabled:            # μόνο ανάπτυξη: χωρίς DIAGNOSTICS το endpoint δεν υπάρχει καν (404)
        app.include_router(diagnostics.router, prefix=API_PREFIX)
    if docs:
        install_openapi(app, settings)
    return app


def __getattr__(name: str):
    if name == "app":
        globals()["app"] = application = create_app()
        overrides = env_overrides(application.state.settings)
        if overrides:                           # π.χ. ένα shell με exported παλιές τιμές του .env
            logging.getLogger(STARTUP_LOGGER).warning("env_overrides_dotenv", extra={"fields": {
                "names": overrides, "effect": "the environment value wins over .env"}})
        return application
    raise AttributeError(name)
