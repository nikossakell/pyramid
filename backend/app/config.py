"""
app/config.py — ρυθμίσεις της εφαρμογής (pydantic-settings: μεταβλητές περιβάλλοντος ή .env στη ρίζα του repo).

Τα ονόματα ακολουθούν το υπάρχον .env.example / docker-compose (docs/backend_spec_v1.md, Τροποποίηση 1).
Όλα τα όρια είναι ΠΡΟΣΧΕΔΙΟ (R7) μέχρι το πάγωμα της πιλοτικής μελέτης.

Μυστικά (JWT_SECRET, ACCESS_KEY_PEPPER, ADMIN_TOKEN) και DATABASE_URL (περιέχει κωδικό) είναι SecretStr και
τα σφάλματα επικύρωσης δεν τυπώνουν τιμές (hide_input_in_errors), ώστε μια αποτυχημένη εκκίνηση να μη
γράψει μυστικό στο log.

Σε ENVIRONMENT=production η εφαρμογή ΑΡΝΕΙΤΑΙ να ξεκινήσει αν: DEMO_MODE=true, κάποιο μυστικό έχει
λιγότερους από MIN_SECRET_LENGTH χαρακτήρες, ή το CORS_ORIGINS περιέχει "*". (Ο έλεγχος «demo τρόφιμα»
γίνεται στο create_app, όταν φορτώνεται ο πίνακας τροφίμων.)

ENVIRONMENT είναι ΥΠΟΧΡΕΩΤΙΚΟ (καμία προεπιλογή, Απόφαση 37 του 2026-11-12): χωρίς αυτό η εφαρμογή δεν ξεκινά.
DEMO_MODE=true επιτρέπεται ΜΟΝΟ με ENVIRONMENT=development· σε κάθε άλλη τιμή η εφαρμογή δεν ξεκινά (Απόφαση 25).
Το ίδιο ισχύει για κάθε demo component της φωτογραφίας (PHOTO_RECOGNIZER / PHOTO_CONTENT_FILTER, 2026-11-16).

DATA_DIR: τοπικά <repo>/data· στο container (κώδικας στο /app) είναι το /data, όπου το docker-compose κάνει mount
το ./data — το ίδιο σημείο που περιμένει και το ai_pipeline/presentation/lexicon.py. Σχετικά paths των CSV
λύνονται ως προς το DATA_DIR.
"""
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from ai_pipeline.vision.face_gate_params import PARAMS as FACE_GATE_PARAMS

ROOT = Path(__file__).resolve().parents[2]
MIN_SECRET_LENGTH = 32
SECRET_FIELDS = ("JWT_SECRET", "ACCESS_KEY_PEPPER", "ADMIN_TOKEN")
MODEL_PINS = ("FOOD_GATE_METADATA_SHA256", "SIGLIP_REVISION", "SIGLIP_SHA256", "NSFW_REVISION", "NSFW_SHA256",
              "FACE_REVISION", "FACE_MODEL_SHA256")
DEFAULT_AVATAR_IDS = ",".join(f"avatar_{i:02d}" for i in range(1, 13))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT / ".env"), env_file_encoding="utf-8", extra="ignore",
                                      case_sensitive=True, hide_input_in_errors=True)

    ENVIRONMENT: Literal["development", "test", "production"]      # υποχρεωτικό· καμία προεπιλογή
    DATABASE_URL: SecretStr
    LOG_LEVEL: str = "INFO"

    # --- πρόσβαση ---
    JWT_SECRET: SecretStr
    JWT_ALGORITHM: Literal["HS256"] = "HS256"          # μόνο HS256: κανένα άλλο αλγόριθμο δεν δέχεται το decode
    ACCESS_TOKEN_TTL_MINUTES: int = Field(720, ge=5, le=7 * 24 * 60)   # ΠΡΟΣΧΕΔΙΟ (ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ: TTL token)
    ACCESS_KEY_PEPPER: SecretStr
    ADMIN_TOKEN: SecretStr
    # ΠΡΟΣΧΕΔΙΟ: αποτυχίες ανά IP σε LOGIN_WINDOW_MINUTES (in-memory, ένας worker). Χαλαρό σκόπιμα: πολλά παιδιά
    # μπορεί να μοιράζονται IP (ακαδημίες, σχολεία). Με κλειδιά 60 bit, 30 δοκιμές / 15 λεπτά (~10^6 τον χρόνο)
    # από μία IP βρίσκουν οποιοδήποτε από 200 κλειδιά κατά μέσο όρο σε ~3·10^9 χρόνια: η ασφάλεια δεν αλλάζει.
    LOGIN_MAX_FAILURES: int = Field(30, ge=1)
    LOGIN_WINDOW_MINUTES: int = Field(15, ge=1)       # ΠΡΟΣΧΕΔΙΟ
    # Ομάδα ελέγχου: σύμφωνα με το πρωτόκολλο δεν χρησιμοποιεί την εφαρμογή κατά τη μελέτη.
    CONTROL_ACCESS_FROM: Optional[date] = None        # ΠΡΟΣΧΕΔΙΟ: από αυτή την ημέρα (APP_TIMEZONE)· κενό = ποτέ
    # Τέλος μελέτης (S19), ομάδα παρέμβασης: ημέρες μελέτης = enrollment_date .. enrollment_date + STUDY_DURATION_DAYS - 1.
    # Από την επόμενη ημέρα: 403 {"study_ended": true} στο login και σε κάθε αίτημα, εκτός αν POST_STUDY_ACCESS=true.
    STUDY_DURATION_DAYS: int = Field(84, ge=1, le=366)    # ΠΡΟΣΧΕΔΙΟ: 12 εβδομάδες (πρωτόκολλο)
    POST_STUDY_ACCESS: bool = False                       # ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ: πρόσβαση μετά το τέλος της μελέτης

    # --- εφαρμογή ---
    DEMO_MODE: bool = False                           # demo φίλτρα/αναγνώριση/seed· μόνο με ENVIRONMENT=development
    # Swagger UI (/docs) και /openapi.json. Κενό = ανοιχτά εκτός production. Σε production δεν επιτρέπονται.
    API_DOCS: Optional[bool] = None
    CORS_ORIGINS: str = ""                            # λίστα χωρισμένη με κόμμα
    APP_TIMEZONE: str = "Europe/Athens"               # ΠΡΟΣΧΕΔΙΟ: «σήμερα», ημέρες, νυχτερινή εργασία
    AVATAR_IDS: str = DEFAULT_AVATAR_IDS              # ΠΡΟΣΧΕΔΙΟ: κλειστή λίστα, ώστε το avatar_id να μη γίνει ελεύθερο κείμενο (R2)

    # --- τρόφιμα και γεύματα ---
    DATA_DIR: Path = ROOT / "data"
    FOODS_CSV: Path = Path("demo_foods.csv")          # ΜΟΝΟ demo μέχρι να υπάρξει πραγματικός πίνακας σύνθεσης
    FOOD_ALIASES_CSV: Path = Path("demo_food_aliases.csv")
    # ΠΡΟΣΧΕΔΙΟ (έγκριση διαιτολόγου): ομάδες όπως τις βλέπει το παιδί (ετικέτα, αν εμφανίζεται, σειρά).
    DISPLAY_FOOD_GROUPS_CSV: Path = Path("display_food_groups.csv")
    # ΠΡΟΣΧΕΔΙΟ (επανέλεγχος με τον πραγματικό πίνακα): πότε ένα τρόφιμο ΠΡΟΤΕΙΝΕΤΑΙ ως εναλλακτικό (alternatives)·
    # ποτέ αυτόματη επιλογή. Κοινή αρχή λέξης ≥ CANDIDATE_PREFIX_MIN γράμματα, ή ομοιότητα ≥ CANDIDATE_MIN_RATIO.
    CANDIDATE_PREFIX_MIN: int = Field(4, ge=2, le=20)
    CANDIDATE_MIN_RATIO: float = Field(0.75, gt=0, le=1)
    MEAL_BACKDATE_DAYS: int = Field(1, ge=0, le=7)    # ΠΡΟΣΧΕΔΙΟ: γεύμα από σήμερα έως τόσες ημέρες πριν
    ALLOW_MEAL_DELETE: bool = False                   # ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ M07: διαγραφή γεύματος από το παιδί
    # «Πλήρης ημέρα» (ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ #3). declared: τη δηλώνει το παιδί (POST /days/{day}/complete). auto: επιπλέον, η
    # νυχτερινή εργασία σημειώνει πλήρη τη χθεσινή ημέρα με ≥ AUTO_COMPLETE_MIN_MEALS επιβεβαιωμένα γεύματα.
    COMPLETE_DAY_MODE: Literal["declared", "auto"] = "declared"   # ΠΡΟΣΧΕΔΙΟ
    AUTO_COMPLETE_MIN_MEALS: int = Field(2, ge=1, le=10)          # ΠΡΟΣΧΕΔΙΟ: ίδιο με τον ορισμό προσήλωσης

    # --- ανατροφοδότηση ---
    EVALUATION_WINDOW_DAYS: int = Field(7, ge=3, le=28)   # ΠΡΟΣΧΕΔΙΟ: συνήθης πρόσληψη στις τελευταίες τόσες ημέρες
    # Krikri (προαιρετικό): χωρίς LLM_BASE_URL ΚΑΙ LLM_MODEL ο presenter δίνει μόνο τα σταθερά κείμενα.
    LLM_BASE_URL: Optional[str] = None
    LLM_MODEL: Optional[str] = None
    PRESENTER_TIMEOUT_SECONDS: float = Field(20.0, gt=0, le=120)   # ΠΡΟΣΧΕΔΙΟ: ανά μήνυμα, μετά σταθερό κείμενο
    # Παραγωγή στο παρασκήνιο (2026-12-01): το GET /feedback/today δεν περιμένει ποτέ το LLM.
    PRESENTER_MAX_ATTEMPTS: int = Field(3, ge=1, le=10)            # ΠΡΟΣΧΕΔΙΟ: κλήσεις LLM ανά (παιδί, ημέρα, μήνυμα)
    PRESENTER_RETRY_INTERVAL_SECONDS: float = Field(300.0, ge=0, le=86_400)   # ΠΡΟΣΧΕΔΙΟ: ελάχιστο διάστημα μεταξύ τους
    PRESENTER_MAX_PENDING: int = Field(20, ge=1, le=1000)          # ΠΡΟΣΧΕΔΙΟ: εκκρεμείς παραγωγές, όλα τα παιδιά μαζί

    # --- φωτογραφία (R4, Κανόνες 7-8) ---
    MAX_PHOTO_BYTES: int = Field(1_048_576, ge=1, le=1_048_576)   # ≤ client_max_body_size του Nginx (1m)
    PHOTO_MAX_EDGE_PX: int = Field(448, ge=64, le=448)            # αυστηρά στον server, ίδιο με τον browser (DPIA)
    PHOTO_REJECT_LIMIT: int = Field(5, ge=1)                       # ΠΡΟΣΧΕΔΙΟ: απορρίψεις ...
    PHOTO_REJECT_WINDOW_HOURS: int = Field(24, ge=1)               # ΠΡΟΣΧΕΔΙΟ: ... σε τόσες ώρες -> αναστολή
    PHOTO_SUSPENSION_HOURS: int = Field(24, ge=1)                  # ΠΡΟΣΧΕΔΙΟ: διάρκεια αναστολής φωτογραφίας
    PHOTO_CONFIDENT_MIN: float = Field(0.80, gt=0, le=1)           # ΠΡΟΣΧΕΔΙΟ: από εδώ «σίγουρο», αλλιώς «ίσως»
    # Επιλογή component ανά κομμάτι (Αποφάσεις 1-3 του 2026-11-16). none = δεν υπάρχει (φωτογραφία 503).
    # DEMO_MODE=true γεμίζει με demo όσα είναι none· ρητή τιμή υπερισχύει (π.χ. demo φίλτρα + πραγματικό OliveGemma).
    # Κάθε demo επιτρέπεται ΜΟΝΟ με ENVIRONMENT=development (ίδιος φραγμός με το DEMO_MODE), αλλιώς η εφαρμογή δεν ξεκινά.
    PHOTO_RECOGNIZER: Literal["none", "demo", "olivegemma"] = "none"
    PHOTO_CONTENT_FILTER: Literal["none", "demo", "real"] = "none"   # real: NSFW + face + food gate #2 (αποτυχία = 503)

    # --- NSFW + food gate #2 (ai_pipeline/vision/content_filter.py)· όλα ΠΡΟΣΧΕΔΙΟ (R7) ---
    # Κατώφλι, φράσεις και προεπεξεργασία του food gate: ΜΟΝΟ από το FOOD_GATE_METADATA.
    FOOD_GATE_METADATA: Path = ROOT / "models" / "food_gate_server" / "food_gate_metadata.json"
    FOOD_GATE_ONNX_DIR: Path = ROOT / "models" / "food_gate_server"
    SIGLIP_DIR: Path = ROOT / "models" / "siglip-base-patch16-224"
    NSFW_DIR: Path = ROOT / "models" / "nsfw_image_detection"
    NSFW_THRESHOLD: float = Field(0.5, gt=0, le=1)                # ΠΡΟΣΧΕΔΙΟ: ΔΕΝ έχει μετρηθεί· P(nsfw) >= -> απόρριψη
    # Pins (Απόφαση 8 του 2026-11-28): αλλάζουν ΜΟΝΟ εδώ, με diff. Override από env μόνο με ENVIRONMENT=development.
    # Το metadata ορίζει κατώφλι, φράσεις, προεπεξεργασία ΚΑΙ το sha256 του ONNX.
    FOOD_GATE_METADATA_SHA256: str = Field("175708827e2257a1ebfdd4226a61589e8da6125c034c1dfbcdf456f6afc1dd67",
                                           pattern=r"^[0-9a-f]{64}$")
    SIGLIP_REVISION: str = Field("7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed", pattern=r"^[0-9a-f]{40}$")
    SIGLIP_SHA256: str = Field("2c63cb7d1f2e95ba501893cbb8faeb4ea9a3af295498d35097126228659c2af8",
                               pattern=r"^[0-9a-f]{64}$")
    NSFW_REVISION: str = Field("96cb0d0342c7afb80cab76ecc58b265fa44da256", pattern=r"^[0-9a-f]{40}$")
    NSFW_SHA256: str = Field("97b2ce64ec146884b37f98ee7944ca4891aa72f6827dc0cb10684a1cbecd5830",
                             pattern=r"^[0-9a-f]{64}$")

    # --- Face gate: YuNet 2026may (ai_pipeline/vision/face_gate.py, docs/decisions/2026-12-01_face_gate.txt) ---
    FACE_GATE_DIR: Path = ROOT / "models" / "face_gate"
    # Κατώφλι και pins: ΜΙΑ πηγή με τον browser, το ai_pipeline/vision/face_gate_params.json (αλλάζει μόνο εκεί, με
    # diff· Απόφαση 21 του 2026-12-01_face_gate). Override από env μόνο για τα pins και μόνο σε development.
    # ΠΡΟΣΧΕΔΙΟ (R7): από τον προκαθορισμένο κανόνα του Σταδίου Δ (Αποφάσεις 17-19), μόνο με κριτήριο ψευδώς
    # θετικών στα food του v1· recall σε πρόσωπα άγνωστο. Μέγιστο score προσώπου >= -> απόρριψη.
    FACE_THRESHOLD: float = Field(FACE_GATE_PARAMS["threshold"], gt=0, le=1)
    # Pins όπως η Απόφαση 8 του 2026-11-28: GitHub opencv/opencv_zoo commit και sha256 του .onnx.
    FACE_REVISION: str = Field(FACE_GATE_PARAMS["revision"], pattern=r"^[0-9a-f]{40}$")
    FACE_MODEL_SHA256: str = Field(FACE_GATE_PARAMS["sha256"], pattern=r"^[0-9a-f]{64}$")

    # --- OliveGemma-3B (ai_pipeline/vision/olivegemma.py)· τοπικά βάρη, καμία κλήση δικτύου ---
    OLIVEGEMMA_DIR: Path = ROOT / "models" / "olivegemma-3b"
    OLIVEGEMMA_DTYPE: Literal["bfloat16", "float32"] = "bfloat16"
    OLIVEGEMMA_THREADS: Optional[int] = Field(None, ge=1)         # torch.set_num_threads· κενό = προεπιλογή torch
    OLIVEGEMMA_TIMEOUT_S: float = Field(600.0, gt=0)              # ΠΡΟΣΧΕΔΙΟ: τοπικά (CPU) μεγάλο· πιλότος σε GPU πολύ μικρότερο
    OLIVEGEMMA_TOPK: int = Field(3, ge=1, le=5)                   # beams = υποψήφια (η 1η πρόταση + alternatives)
    OLIVEGEMMA_INGREDIENTS: bool = False                          # ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ διαιτολόγου (S08στ): components
    OLIVEGEMMA_SHA256: Optional[str] = None                       # του model.safetensors· διαφορά = δεν φορτώνεται (503)
    OLIVEGEMMA_MAX_QUEUE: int = Field(2, ge=0)                    # ΠΡΟΣΧΕΔΙΟ: αιτήματα σε αναμονή· πάνω από αυτό 503 photo_busy
    OLIVEGEMMA_PRELOAD: bool = False                              # true: φόρτωση στην εκκίνηση· false: στο πρώτο αίτημα
    OLIVEGEMMA_LABEL_MAP_CSV: Path = Path("olivegemma_label_map.csv")   # ΠΡΟΣΧΕΔΙΟ demo (Απόφαση 5)

    @field_validator("LLM_BASE_URL", "LLM_MODEL", "OLIVEGEMMA_SHA256", "OLIVEGEMMA_THREADS", mode="before")
    @classmethod
    def _empty_str(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("CONTROL_ACCESS_FROM", "API_DOCS", mode="before")
    @classmethod
    def _empty_date(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("APP_TIMEZONE")
    @classmethod
    def _known_timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError(f"unknown time zone {v!r}") from e
        return v

    @property
    def docs_enabled(self) -> bool:
        return self.API_DOCS if self.API_DOCS is not None else self.ENVIRONMENT != "production"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def avatar_ids(self) -> frozenset[str]:
        return frozenset(a.strip() for a in self.AVATAR_IDS.split(",") if a.strip())

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.APP_TIMEZONE)

    def data_path(self, path: Path) -> Path:
        return path if path.is_absolute() else self.DATA_DIR / path

    # Ενεργές τιμές ανά component: το DEMO_MODE είναι συντόμευση που γεμίζει μόνο όσα έμειναν none.
    @property
    def photo_recognizer(self) -> str:
        return "demo" if self.PHOTO_RECOGNIZER == "none" and self.DEMO_MODE else self.PHOTO_RECOGNIZER

    @property
    def photo_content_filter(self) -> str:
        return "demo" if self.PHOTO_CONTENT_FILTER == "none" and self.DEMO_MODE else self.PHOTO_CONTENT_FILTER

    @property
    def photo_demo_components(self) -> list[str]:
        return [name for name, value in (("recognizer", self.photo_recognizer),
                                         ("content_filter", self.photo_content_filter)) if value == "demo"]

    @property
    def overridden_model_pins(self) -> list[str]:
        return [n for n in MODEL_PINS if getattr(self, n) != type(self).model_fields[n].default]

    @model_validator(mode="after")
    def _model_pin_guard(self) -> "Settings":
        if self.ENVIRONMENT != "development" and self.overridden_model_pins:
            raise ValueError("refusing to start: model pins can be overridden only with ENVIRONMENT=development: "
                             + ", ".join(self.overridden_model_pins))
        return self

    @model_validator(mode="after")
    def _production_guard(self) -> "Settings":
        if self.ENVIRONMENT != "production":
            return self
        problems = []
        if self.DEMO_MODE:
            problems.append("DEMO_MODE must be false")
        problems += [f"PHOTO_{c.upper()} must not be demo" for c in self.photo_demo_components
                     if getattr(self, f"PHOTO_{c.upper()}") == "demo"]
        problems +=[f"{name} shorter than {MIN_SECRET_LENGTH} characters" for name in SECRET_FIELDS
                     if len(getattr(self, name).get_secret_value()) < MIN_SECRET_LENGTH]
        if "*" in self.cors_origins:
            problems.append('CORS_ORIGINS must not contain "*"')
        if self.API_DOCS:
            problems.append("API_DOCS must not be true (Swagger only outside production)")
        if problems:
            raise ValueError("refusing to start in production: " + "; ".join(problems))
        return self

    @model_validator(mode="after")
    def _demo_guard(self) -> "Settings":
        """DEMO_MODE μόνο με ENVIRONMENT=development. (Το production έχει το δικό του μήνυμα, πιο πάνω.)"""
        if self.ENVIRONMENT in ("development", "production"):
            return self
        if self.DEMO_MODE:
            raise ValueError("refusing to start: DEMO_MODE=true is allowed only with ENVIRONMENT=development")
        if self.photo_demo_components:
            raise ValueError("refusing to start: demo photo components (PHOTO_RECOGNIZER / PHOTO_CONTENT_FILTER) "
                             "are allowed only with ENVIRONMENT=development")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
