"""Ρυθμίσεις: σε ENVIRONMENT=production η εφαρμογή αρνείται να ξεκινήσει με επικίνδυνες ρυθμίσεις."""
import pytest
from pydantic import ValidationError

from app.main import create_app

from .conftest import DATA, SECRETS, build_app, make_settings

PROD = {"ENVIRONMENT": "production", "CORS_ORIGINS": "https://pyramid.example.org"}


@pytest.fixture
def real_foods():
    """Foods are in the database (migration 005): production starts without any food file setting."""
    return {}


def test_valid_production_settings_start(real_foods):
    app = create_app(make_settings(**PROD, **real_foods))
    assert app.state.settings.ENVIRONMENT == "production"
    assert app.openapi_url is None and app.docs_url is None          # χωρίς /docs εκτός development


@pytest.mark.parametrize("overrides, problem", [
    ({"JWT_SECRET": "Qz7-weak-jwt"}, "JWT_SECRET shorter than 32"),
    ({"ACCESS_KEY_PEPPER": "Pq9-weak-pepper"}, "ACCESS_KEY_PEPPER shorter than 32"),
    ({"STAFF_TOTP_KEY": ""}, "STAFF_TOTP_KEY must be a Fernet key"),
    ({"STAFF_TOTP_KEY": "Fk8-not-a-fernet-key-" + "x" * 23}, "STAFF_TOTP_KEY must be a Fernet key"),
    ({"ADMIN_ALLOWED_CIDRS": "10.0.0.0/8,vpn"}, "ADMIN_ALLOWED_CIDRS: not a network"),
    ({"CORS_ORIGINS": "https://a.example.org, *"}, 'CORS_ORIGINS must not contain "*"'),
])
def test_production_refuses_to_start(overrides, problem):
    with pytest.raises(ValidationError) as e:
        create_app(make_settings(**{**PROD, **overrides}))
    assert problem in str(e.value)
    for value in [*SECRETS.values(), *overrides.values()]:      # κανένα μυστικό στο μήνυμα σφάλματος
        if isinstance(value, str) and len(value) >= 5 and value != "https://a.example.org, *":
            assert value not in str(e.value)


def test_production_starts_without_food_tables_and_reports_foods_unavailable():
    """No built-in food list: an unmigrated or empty database gives foods_unavailable, never demo foods."""
    from app.services.food_catalog import FoodsUnavailable
    app = create_app(make_settings(**PROD))
    with pytest.raises(FoodsUnavailable):
        app.state.catalog_store.current()


def test_development_allows_short_secrets():
    s = make_settings(ENVIRONMENT="development", JWT_SECRET="dev")
    assert s.JWT_SECRET.get_secret_value() == "dev"


@pytest.mark.parametrize("environment", ["test", "development", "production"])
def test_there_is_no_demo_mode(environment, monkeypatch):
    """DEMO_MODE was removed on 2026-12-04: an old .env line is ignored and changes nothing."""
    monkeypatch.setenv("DEMO_MODE", "true")
    extra = {**PROD} if environment == "production" else {"ENVIRONMENT": environment}
    s = make_settings(**extra)
    assert not hasattr(s, "DEMO_MODE")
    assert (s.PHOTO_RECOGNIZER, s.PHOTO_CONTENT_FILTER) == ("none", "none")


def test_environment_is_required(monkeypatch):
    """Χωρίς ENVIRONMENT (ούτε μεταβλητή, ούτε .env) η εφαρμογή δεν ξεκινά (Απόφαση 37)."""
    from app.config import Settings
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    base = {"DATABASE_URL": "sqlite://", **SECRETS}
    with pytest.raises(ValidationError, match="ENVIRONMENT") as e:
        Settings(_env_file=None, **base)
    assert all(secret not in str(e.value) for secret in SECRETS.values())
    monkeypatch.setenv("ENVIRONMENT", "development")                              # από το περιβάλλον
    assert Settings(_env_file=None, **base).ENVIRONMENT == "development"


def test_env_example_sets_environment():
    lines = (DATA.parent / ".env.example").read_text(encoding="utf-8").splitlines()
    assert "ENVIRONMENT=development" in lines                                     # ο οδηγός ρύθμισης το ορίζει


def test_startup_logs_no_warning_without_problems(caplog):
    import logging
    with caplog.at_level(logging.WARNING, logger="pyramid.startup"):
        create_app(make_settings(ENVIRONMENT="development"))
    assert not [r for r in caplog.records if r.name == "pyramid.startup"]


def test_candidate_thresholds_are_settings():
    s = make_settings()
    assert (s.CANDIDATE_PREFIX_MIN, s.CANDIDATE_MIN_RATIO) == (4, 0.75)            # ΠΡΟΣΧΕΔΙΟ
    resolver = build_app().state.catalog_store.current().resolver
    assert (resolver.candidate_prefix_min, resolver.candidate_min_ratio) == (4, 0.75)
    strict = build_app(CANDIDATE_PREFIX_MIN=9, CANDIDATE_MIN_RATIO=0.99).state.catalog_store.current().resolver
    assert resolver.candidates("σπανακόπιτα") == ["spinach"] and strict.candidates("σπανακόπιτα") == []
    for bad in ({"CANDIDATE_PREFIX_MIN": 0}, {"CANDIDATE_MIN_RATIO": 0}, {"CANDIDATE_MIN_RATIO": 1.5}):
        with pytest.raises(ValidationError):
            make_settings(**bad)


def test_empty_control_access_from_means_never_and_bad_timezone_rejected():
    assert make_settings(CONTROL_ACCESS_FROM="").CONTROL_ACCESS_FROM is None
    with pytest.raises(ValidationError, match="unknown time zone"):
        make_settings(APP_TIMEZONE="Mars/Olympus")


def test_secrets_hidden_in_repr():
    s = make_settings()
    assert SECRETS["JWT_SECRET"] not in repr(s) and "sqlite://" not in repr(s)


def test_admin_token_setting_is_gone(monkeypatch):
    """Το κοινό X-Admin-Token αντικαταστάθηκε (Απόφαση 2026-12-13, κονσόλα): μια παλιά γραμμή .env αγνοείται."""
    monkeypatch.setenv("ADMIN_TOKEN", "old-shared-token")
    assert not hasattr(make_settings(), "ADMIN_TOKEN")


@pytest.mark.parametrize("host, allowed", [("127.0.0.1", True), ("::1", True), ("10.1.2.3", False),
                                           ("testclient", False), (None, False), ("", False)])
def test_admin_ip_allowed_default_is_localhost_only(host, allowed):
    assert make_settings().admin_ip_allowed(host) is allowed
