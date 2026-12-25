"""Κοινά fixtures των tests του API: εφαρμογή με SQLite in-memory, συμμετέχοντες, login, έλεγχος R1."""
import re
from datetime import date
from pathlib import Path
from typing import Any, Optional

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.clock import utcnow
from app.core.security import (create_admin_token, generate_access_key, generate_staff_key, key_hmac,
                               normalize_access_key, normalize_staff_key, staff_key_hmac)
from app.db.base import Base
from app.db.models import Participant, Staff
from app.main import create_app

# STAFF_TOTP_KEY: κλειδί Fernet ΜΟΝΟ για τα tests (32 bytes 0x01 σε urlsafe base64)· ποτέ πραγματικό κλειδί.
SECRETS = {"JWT_SECRET": "j" * 40, "ACCESS_KEY_PEPPER": "p" * 40,
           "STAFF_TOTP_KEY": "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="}
LOCAL_CLIENT = ("127.0.0.1", 50000)        # στο προεπιλεγμένο ADMIN_ALLOWED_CIDRS (το «testclient» δεν είναι IP)
FIXTURE_TOTP_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"   # μυστικό TOTP μόνο για tests
DATA = Path(__file__).resolve().parents[3] / "data"
# Ολόκληρη η τιμή πρέπει να είναι ISO 8601 (fullmatch), και μόνο σε πεδία ημερομηνίας με γνωστό όνομα.
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_ISO_DATETIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})")   # π.χ. created_at
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
DATE_FIELDS = frozenset({"created_at", "updated_at", "eaten_on", "day", "at", "enrolled_on", "opened_at",
                         "completed_at"})
# Κείμενο που διαβάζει το παιδί: καμία εξαίρεση για ημερομηνία, ώρα ή αναγνωριστικό.
TEXT_FIELDS = frozenset({"text", "name_el", "label_el", "message", "title", "detail"})


def _nutrient_names_with_digits() -> list[str]:
    import csv
    with (DATA / "nutrient_names_el.csv").open(encoding="utf-8", newline="") as f:
        return [r["name_el"] for r in csv.DictReader(f) if re.search(r"\d", r["name_el"])]


# Το όνομα θρεπτικού «βιταμίνη B12» δεν είναι αριθμητική τιμή· ο validator του 4.2 το εξαιρεί ρητά (V-NUM).
NAMES_WITH_DIGITS = _nutrient_names_with_digits()


def assert_no_numbers(obj: Any, path: str = "$", *, allow_int_keys: frozenset = frozenset(),
                      _key: Optional[str] = None) -> None:
    """R1: σε απάντηση προς το παιδί κανένας αριθμός (int/float) και κανένα ψηφίο σε κείμενο. Εξαιρέσεις, μόνο αυτές:
      - ημερομηνία / χρονοσφραγίδα: ΜΟΝΟ σε πεδίο του DATE_FIELDS και ΜΟΝΟ αν ολόκληρη η τιμή είναι ISO 8601·
      - αναγνωριστικό: ολόκληρη η τιμή κανονικό UUID, σε πεδίο που ΔΕΝ είναι κείμενο προς το παιδί (TEXT_FIELDS)·
      - όνομα θρεπτικού του λεξικού με ψηφίο (μόνο «βιταμίνη B12», Απόφαση 23 του 2026-11-10)·
      - allow_int_keys: ακέραιος σε ρητά ονομασμένο πεδίο, ΜΟΝΟ όπου το ζητά ο καλών (σήμερα: `sort` του
        /food-groups, σειρά εμφάνισης — Απόφαση 28 του 2026-11-12· `levels_open`, `meals`, `groups` του
        /game/state, τιμές του Fridge Fight, 2026-12-25). Ποτέ γενική εξαίρεση.
    Ψηφία μέσα σε κείμενο (text, name_el, label_el, μηνύματα) πιάνονται πάντα, ακόμα κι αν μοιάζουν με ημερομηνία."""
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        if isinstance(obj, int) and _key is not None and _key in allow_int_keys:
            return
        raise AssertionError(f"number at {path}: {obj!r}")
    if isinstance(obj, str):
        if _key in DATE_FIELDS and (_ISO_DATE.fullmatch(obj) or _ISO_DATETIME.fullmatch(obj)):
            return
        if _key not in TEXT_FIELDS and _UUID.fullmatch(obj):
            return
        text = obj
        for name in NAMES_WITH_DIGITS:
            text = re.sub(re.escape(name), " ", text, flags=re.IGNORECASE)
        assert not re.search(r"\d", text), f"digit in text at {path}: {obj!r}"
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            assert k not in {"grams", "research_values", "usual_intake", "nutrients"}, f"forbidden key {path}.{k}"
            assert_no_numbers(v, f"{path}.{k}", allow_int_keys=allow_int_keys, _key=k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):                      # λίστα: ισχύει το όνομα του πεδίου που την περιέχει
            assert_no_numbers(v, f"{path}[{i}]", allow_int_keys=allow_int_keys, _key=_key)


def make_settings(**overrides) -> Settings:
    """ENVIRONMENT=test unless the test sets it."""
    values = {"ENVIRONMENT": "test", "DATABASE_URL": "sqlite://", **SECRETS, **overrides}
    return Settings(_env_file=None, **values)


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FIXTURE_FILES = {t: FIXTURES / f"fixture_{t}.csv" for t in ("food_sources", "nutrients", "foods", "food_nutrients",
                                                          "food_portions", "food_aliases", "olivegemma_label_map")}


def seed_fixture_foods(app) -> None:
    """Load the test fixture foods (backend/tests/fixtures/fixture_*.csv) into the test database. Tests only."""
    from app.services.food_catalog import drv_unit_numerators
    from app.services.food_data import load_food_tables
    ref = app.state.catalog_store.ref
    with app.state.sessionmaker() as session:
        load_food_tables(session, FIXTURE_FILES, display_groups=ref.display_codes(),
                         drv_units=drv_unit_numerators(ref.efsa_drv_csv))
        session.commit()


def build_app(seed_foods: bool = True, fake_photo: bool = False, **overrides):
    """fake_photo=True: the photo pipeline is made of the test fakes (tests/fakes.py), as if the models were loaded."""
    app = create_app(make_settings(**overrides))
    Base.metadata.create_all(app.state.engine)
    if seed_foods:
        seed_fixture_foods(app)
    if fake_photo:
        from tests.fakes import install_fake_pipeline
        install_fake_pipeline(app)
    return app


@pytest.fixture
def settings_overrides() -> dict:
    """Τα tests που θέλουν άλλες ρυθμίσεις το ξαναορίζουν (e.g. fake_photo=True for the fake photo pipeline)."""
    return {}


@pytest.fixture
def app(settings_overrides):
    application = build_app(**settings_overrides)
    yield application
    application.state.engine.dispose()


@pytest.fixture
def client(app):
    with TestClient(app, client=LOCAL_CLIENT) as c:
        yield c


@pytest.fixture
def db(app):
    with app.state.sessionmaker() as session:
        yield session


def add_participant(app, arm: str = "intervention", sex: str = "F", age: int = 12, active: bool = True,
                    enrollment_date: Optional[date] = None) -> tuple[Participant, str]:
    key = generate_access_key()
    pepper = app.state.settings.ACCESS_KEY_PEPPER.get_secret_value()
    with app.state.sessionmaker() as s:
        p = Participant(key_hmac=key_hmac(normalize_access_key(key), pepper), sex=sex, age_years_at_enrollment=age,
                        arm=arm, active=active, enrollment_date=enrollment_date or date(2026, 11, 2))
        s.add(p)
        s.commit()
        return p, key


def login(client, key: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"access_key": key})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def child(app, client):
    """Ενεργός συμμετέχων της ομάδας παρέμβασης, με headers για αιτήματα."""
    p, key = add_participant(app)
    return p, key, login(client, key)


def add_staff(app, role: str = "pi", label: Optional[str] = None, active: bool = True,
              secret: str = FIXTURE_TOTP_SECRET) -> tuple[Staff, str]:
    """Λογαριασμός προσωπικού στη βάση των tests (ποτέ πραγματικός): (staff, κλειδί)."""
    from app.services.staff_service import encrypt_secret
    settings = app.state.settings
    key = generate_staff_key()
    with app.state.sessionmaker() as s:
        staff = Staff(label=label or f"{role}-{key[:4].lower()}", role=role,
                      key_hmac=staff_key_hmac(normalize_staff_key(key), settings.ACCESS_KEY_PEPPER.get_secret_value()),
                      totp_secret_enc=encrypt_secret(settings, secret), active=active, failed_attempts=0)
        s.add(staff)
        s.commit()
        s.refresh(staff)
        s.expunge(staff)
        return staff, key


def admin_headers(app, role: str = "pi", staff: Optional[Staff] = None) -> dict:
    """Token κονσόλας για ένα νέο λογαριασμό του ρόλου (ή τον staff), χωρίς τη ροή login (βλ. test_staff_auth.py)."""
    if staff is None:
        staff, _ = add_staff(app, role=role)
    token, _ = create_admin_token(staff.id, role, app.state.settings.JWT_SECRET.get_secret_value(), 30, utcnow())
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin(app):
    """Headers κονσόλας με ρόλο pi (όλα τα admin endpoints)."""
    return admin_headers(app, "pi")
