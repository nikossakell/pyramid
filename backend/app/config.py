"""
app/config.py — ρυθμίσεις της εφαρμογής (pydantic-settings: μεταβλητές περιβάλλοντος ή .env στη ρίζα του repo).

Τα ονόματα ακολουθούν το υπάρχον .env.example / docker-compose (docs/backend_spec_v1.md, Τροποποίηση 1).
Όλα τα όρια είναι ΠΡΟΣΧΕΔΙΟ (R7) μέχρι το πάγωμα της πιλοτικής μελέτης.

Μυστικά (JWT_SECRET, ACCESS_KEY_PEPPER, STAFF_TOTP_KEY) και DATABASE_URL (περιέχει κωδικό) είναι SecretStr και
τα σφάλματα επικύρωσης δεν τυπώνουν τιμές (hide_input_in_errors), ώστε μια αποτυχημένη εκκίνηση να μη
γράψει μυστικό στο log.

Σε ENVIRONMENT=production η εφαρμογή ΑΡΝΕΙΤΑΙ να ξεκινήσει αν: κάποιο μυστικό έχει
λιγότερους από MIN_SECRET_LENGTH χαρακτήρες, το STAFF_TOTP_KEY δεν είναι κλειδί Fernet, το CORS_ORIGINS περιέχει "*"
ή API_DOCS=true.

Κονσόλα ερευνητή (Απόφαση 2026-12-13, docs/admin_console.md): λογαριασμοί προσωπικού (πίνακας staff, μόνο με
scripts/staff.py) με κλειδί + υποχρεωτικό TOTP. Το /admin/* και η είσοδος προσωπικού μόνο από ADMIN_ALLOWED_CIDRS
(δεύτερο επίπεδο μετά τον Nginx). Η IP είναι το request.client.host, που το uvicorn παίρνει από το X-Forwarded-For
ΜΟΝΟ για αιτήματα από το FORWARDED_ALLOW_IPS (ο Nginx).

ENVIRONMENT είναι ΥΠΟΧΡΕΩΤΙΚΟ (καμία προεπιλογή, Απόφαση 37 του 2026-11-12): χωρίς αυτό η εφαρμογή δεν ξεκινά.
There is no demo mode (DEMO_MODE and the demo photo components were removed on 2026-12-04).

DATA_DIR: τοπικά <repo>/data· στο container (κώδικας στο /app) είναι το /data, όπου το docker-compose κάνει mount
το ./data — το ίδιο σημείο που περιμένει και το ai_pipeline/presentation/lexicon.py. Σχετικά paths των CSV
λύνονται ως προς το DATA_DIR.
"""
from datetime import date
from ipaddress import ip_address, ip_network, IPv4Network, IPv6Network
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from ai_pipeline.vision.face_gate_params import PARAMS as FACE_GATE_PARAMS

ROOT = Path(__file__).resolve().parents[2]
MIN_SECRET_LENGTH = 32
SECRET_FIELDS = ("JWT_SECRET", "ACCESS_KEY_PEPPER")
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
    # --- κονσόλα ερευνητή: προσωπικό με κλειδί + TOTP (scripts/staff.py, docs/admin_console.md) ---
    # Κλειδί Fernet για την κρυπτογράφηση του μυστικού TOTP στη βάση (staff.totp_secret_enc). Κενό = καμία είσοδος
    # προσωπικού (401 όπως κάθε λάθος κλειδί). Δημιουργία: python -c "from cryptography.fernet import Fernet;
    # print(Fernet.generate_key().decode())". Ποτέ σε log.
    STAFF_TOTP_KEY: Optional[SecretStr] = None
    # /admin/* και είσοδος προσωπικού μόνο από αυτά τα δίκτυα (VPN του ΑΠΘ στην παραγωγή). Λίστα με κόμμα.
    ADMIN_ALLOWED_CIDRS: str = "127.0.0.1/32,::1/128"
    ADMIN_TOKEN_TTL_MINUTES: int = Field(30, ge=5, le=240)          # ΠΡΟΣΧΕΔΙΟ: διάρκεια token κονσόλας
    STAFF_TOTP_MAX_FAILURES: int = Field(5, ge=1, le=20)            # λάθος κωδικοί στη σειρά -> κλείδωμα
    STAFF_LOCK_MINUTES: int = Field(15, ge=1, le=24 * 60)           # διάρκεια κλειδώματος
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
    # Swagger UI (/docs) και /openapi.json. Κενό = ανοιχτά εκτός production. Σε production δεν επιτρέπονται.
    API_DOCS: Optional[bool] = None
    CORS_ORIGINS: str = ""                            # λίστα χωρισμένη με κόμμα
    APP_TIMEZONE: str = "Europe/Athens"               # ΠΡΟΣΧΕΔΙΟ: «σήμερα», ημέρες, νυχτερινή εργασία
    AVATAR_IDS: str = DEFAULT_AVATAR_IDS              # ΠΡΟΣΧΕΔΙΟ: κλειστή λίστα, ώστε το avatar_id να μη γίνει ελεύθερο κείμενο (R2)

    # --- τρόφιμα και γεύματα ---
    DATA_DIR: Path = ROOT / "data"
    # Foods, aliases, portions and the OliveGemma label map are in the database (migration 005, `make seed`).
    # ΠΡΟΣΧΕΔΙΟ (έγκριση διαιτολόγου): ομάδες όπως τις βλέπει το παιδί (ετικέτα, αν εμφανίζεται, σειρά).
    DISPLAY_FOOD_GROUPS_CSV: Path = Path("display_food_groups.csv")
    # ΠΡΟΣΧΕΔΙΟ (επανέλεγχος με τον πραγματικό πίνακα): πότε ένα τρόφιμο ΠΡΟΤΕΙΝΕΤΑΙ ως εναλλακτικό (alternatives)·
    # ποτέ αυτόματη επιλογή. Κοινή αρχή λέξης ≥ CANDIDATE_PREFIX_MIN γράμματα, ή ομοιότητα ≥ CANDIDATE_MIN_RATIO.
    CANDIDATE_PREFIX_MIN: int = Field(4, ge=2, le=20)
    CANDIDATE_MIN_RATIO: float = Field(0.75, gt=0, le=1)
    MEAL_BACKDATE_DAYS: int = Field(1, ge=0, le=7)    # ΠΡΟΣΧΕΔΙΟ: γεύμα από σήμερα έως τόσες ημέρες πριν
    # «Πλήρης ημέρα» (Απόφαση 2026-12-17: αυτόματη). auto: ημέρα που πέρασε (APP_TIMEZONE) με ≥ AUTO_COMPLETE_MIN_MEALS
    # επιβεβαιωμένα γεύματα είναι πλήρης· τη σημειώνει η νυχτερινή εργασία και, αν εκείνη δεν έτρεξε, το GET /days.
    # Το PWA δεν έχει πια κουμπί δήλωσης. declared: μόνο με POST /days/{day}/complete (παλιά συμπεριφορά, για scripts).
    COMPLETE_DAY_MODE: Literal["declared", "auto"] = "auto"       # ΠΡΟΣΧΕΔΙΟ
    AUTO_COMPLETE_MIN_MEALS: int = Field(2, ge=1, le=10)          # ΠΡΟΣΧΕΔΙΟ: ίδιο με τον ορισμό προσήλωσης

    # Ώρα (APP_TIMEZONE) που είναι έτοιμο το πακέτο της χθεσινής ημέρας: το timer του παιχνιδιού μετρά ως αυτήν. Ίδια με το cron του
    # daily_card_drops. Αν η εργασία δεν έτρεξε, το πακέτο φτιάχνεται στο πρώτο GET /cards μετά από αυτή την ώρα.
    CARD_PACK_HOUR: int = Field(3, ge=0, le=23)                   # ΠΡΟΣΧΕΔΙΟ

    # --- ανατροφοδότηση ---
    EVALUATION_WINDOW_DAYS: int = Field(7, ge=3, le=28)   # ΠΡΟΣΧΕΔΙΟ: συνήθης πρόσληψη στις τελευταίες τόσες ημέρες
    # approved: κανένα μοντέλο· κείμενο Krikri μόνο αν το ενέκρινε ο γιατρός (data/presenter_approved_el.json), αλλιώς το
    # σταθερό. live: το Krikri γράφει στο παρασκήνιο, όπως πριν από τις 2026-12-30.
    PRESENTER_MODE: Literal["approved", "live"] = "approved"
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
    PHOTO_RECOGNIZER: Literal["none", "gate_only", "olivegemma"] = "none"  # gate_only: μόνο τα gates, το παιδί γράφει τι είναι
    PHOTO_CONTENT_FILTER: Literal["none", "real"] = "none"   # real: NSFW + face + food gate #2 (αποτυχία = 503)
    # Ρυθμισμένος recognizer που δεν δουλεύει (δεν φόρτωσε, timeout, σφάλμα): true = η φωτογραφία περνά τα gates και
    # συνεχίζει όπως στο gate_only (recognized=false, το παιδί γράφει τι είναι)· false = 503 / απόρριψη όπως πριν.
    PHOTO_RECOGNIZER_FALLBACK: bool = False
    # --- Βοηθός (POST /ask, RAG 5.2: ai_pipeline/rag/rag_qa.py) ---
    # false = 501 όπως πριν. Θέλει LLM_BASE_URL + LLM_MODEL και το ευρετήριο (make rag). Όλα ΠΡΟΣΧΕΔΙΟ (§6 των docs).
    ASK_ENABLED: bool = False
    RAG_DB_DIR: Path = ROOT / "backend" / "rag_db"
    # Γνωστό θέμα χωρίς κάρτα: απάντηση από τα αγγλικά αποσπάσματα της EFSA (παλιά ροή). Κλειστό: Σ2, χωρίς μοντέλο.
    ASK_EFSA_FALLBACK: bool = False
    RAG_ALLOW_DRAFT: bool = False                  # ευρετήριο με μη εγκεκριμένες πηγές: ΜΟΝΟ εκτός production
    RAG_E5_REVISION: Optional[str] = None          # pin του multilingual-e5-large (κενό = ό,τι έχει η cache)
    RAG_PRELOAD: bool = False                      # true: φόρτωση e5 + ευρετηρίου στην εκκίνηση· false: στο 1ο αίτημα
    ASK_TOP_K: int = Field(4, ge=1, le=8)
    ASK_MIN_SIMILARITY: float = Field(0.765, ge=0, le=1)   # κάτω από αυτό: «δεν έχω πληροφορία» χωρίς μοντέλο
    ASK_TIMEOUT_SECONDS: float = Field(120.0, gt=0, le=600)
    ASK_MAX_PER_DAY: int = Field(30, ge=1)         # ερωτήσεις ανά παιδί και ημέρα (APP_TIMEZONE), μετά 429

    # --- αυτόματα alerts κινδύνου (data/risk_lexicon.json· Απόφαση 2026-12-13, docs/admin_console.md) ---
    # Ίδιος έλεγχος στο /ask και στο /meals/text. false (προεπιλογή) μέχρι να εγκρίνει ο παιδίατρος το λεξικό: τότε
    # δεν γράφεται τίποτα (ούτε σήμα στο audit). Το παιδί βλέπει τα ίδια είτε true είτε false.
    RISK_AUTO_ALERTS_ENABLED: bool = False
    RISK_MEDIUM_THRESHOLD: int = Field(3, ge=1, le=50)       # [*παιδίατρος] σήματα medium ...
    RISK_MEDIUM_WINDOW_DAYS: int = Field(7, ge=1, le=90)     # [*παιδίατρος] ... σε τόσες ημέρες -> alert
    # Μήνυμα παιδιού προς την ομάδα (POST /me/help-message): ενεργό μόνο μαζί με τα αυτόματα alerts (κάποιος το βλέπει).
    HELP_MESSAGE_MAX_PER_DAY: int = Field(3, ge=1, le=20)    # [*SOP] μηνύματα ανά κωδικό σε 24 ώρες

    # --- email για τα alerts (python -m app.jobs.alert_notifications από cron / systemd timer κάθε 5 λεπτά) ---
    # Σταθερό, ελάχιστο κείμενο: ποτέ κωδικός, κατηγορία ή σύνδεσμος με ids. STARTTLS υποχρεωτικό.
    ALERT_EMAIL_ENABLED: bool = False
    ALERT_EMAIL_TO: str = ""                                  # λίστα με κόμμα
    SMTP_HOST: str = ""
    SMTP_PORT: int = Field(587, ge=1, le=65535)
    SMTP_USER: str = ""
    SMTP_PASSWORD: Optional[SecretStr] = None
    SMTP_FROM: str = ""
    SMTP_TIMEOUT_SECONDS: float = Field(20.0, gt=0, le=120)
    ALERT_REMIND_HOURS: int = Field(4, ge=1, le=72)           # [*SOP] υπενθύμιση όσο ένα alert μένει «new»
    ALERT_SUMMARY_HOUR: int = Field(8, ge=0, le=23)           # [*SOP] ώρα (APP_TIMEZONE) της ημερήσιας σύνοψης
    ALERT_EMAIL_MAX_ATTEMPTS: int = Field(5, ge=1, le=50)     # αποστολές ανά email πριν γίνει failed

    # Διαγνωστικά για την ανάπτυξη (ΟΧΙ σε production): ανάλυση ανά στάδιο στις απαντήσεις φωτογραφίας και feedback,
    # GET /diagnostics. Μόνο κλειστές τιμές (κατάσταση, ms), ποτέ σκορ μοντέλων, URL ή μηνύματα σφαλμάτων.
    DIAGNOSTICS: bool = False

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

    @field_validator("LLM_BASE_URL", "LLM_MODEL", "OLIVEGEMMA_SHA256", "OLIVEGEMMA_THREADS", "RAG_E5_REVISION",
                     mode="before")
    @classmethod
    def _empty_str(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("STAFF_TOTP_KEY", "SMTP_PASSWORD", mode="before")
    @classmethod
    def _empty_secret(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("ADMIN_ALLOWED_CIDRS")
    @classmethod
    def _valid_cidrs(cls, v: str) -> str:
        nets = [n.strip() for n in v.split(",") if n.strip()]
        for n in nets:
            try:
                ip_network(n, strict=False)
            except ValueError as e:
                raise ValueError(f"ADMIN_ALLOWED_CIDRS: not a network: {n!r}") from e
        return v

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
    def diagnostics_enabled(self) -> bool:
        return self.DIAGNOSTICS and self.ENVIRONMENT != "production"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def avatar_ids(self) -> frozenset[str]:
        return frozenset(a.strip() for a in self.AVATAR_IDS.split(",") if a.strip())

    @property
    def alert_email_to(self) -> list[str]:
        return [a.strip() for a in self.ALERT_EMAIL_TO.split(",") if a.strip()]

    @model_validator(mode="after")
    def _alert_email_complete(self) -> "Settings":
        if self.ALERT_EMAIL_ENABLED:
            missing = [n for n, v in (("ALERT_EMAIL_TO", self.alert_email_to), ("SMTP_HOST", self.SMTP_HOST.strip()),
                                      ("SMTP_FROM", self.SMTP_FROM.strip())) if not v]
            if missing:
                raise ValueError("ALERT_EMAIL_ENABLED=true needs " + ", ".join(missing))
        return self

    @property
    def admin_networks(self) -> list[IPv4Network | IPv6Network]:
        return [ip_network(n.strip(), strict=False) for n in self.ADMIN_ALLOWED_CIDRS.split(",") if n.strip()]

    def admin_ip_allowed(self, host: Optional[str]) -> bool:
        """Είναι η IP του αιτήματος σε κάποιο από τα ADMIN_ALLOWED_CIDRS; (όχι IP, π.χ. «testclient» -> όχι)"""
        try:
            addr = ip_address(host or "")
        except ValueError:
            return False
        return any(addr in net for net in self.admin_networks)

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.APP_TIMEZONE)

    def data_path(self, path: Path) -> Path:
        return path if path.is_absolute() else self.DATA_DIR / path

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
        problems = [f"{name} shorter than {MIN_SECRET_LENGTH} characters" for name in SECRET_FIELDS
                     if len(getattr(self, name).get_secret_value()) < MIN_SECRET_LENGTH]
        if not _is_fernet_key(self.STAFF_TOTP_KEY):
            problems.append("STAFF_TOTP_KEY must be a Fernet key (docs/admin_console.md)")
        if "*" in self.cors_origins:
            problems.append('CORS_ORIGINS must not contain "*"')
        if self.API_DOCS:
            problems.append("API_DOCS must not be true (Swagger only outside production)")
        if self.DIAGNOSTICS:
            problems.append("DIAGNOSTICS must not be true (development only)")
        if self.RAG_ALLOW_DRAFT:
            problems.append("RAG_ALLOW_DRAFT must not be true (only approved RAG sources in production)")
        if problems:
            raise ValueError("refusing to start in production: " + "; ".join(problems))
        return self


def _is_fernet_key(key: Optional[SecretStr]) -> bool:
    if key is None:
        return False
    from cryptography.fernet import Fernet
    try:
        Fernet(key.get_secret_value().encode())
    except (ValueError, TypeError):
        return False
    return True


@lru_cache
def get_settings() -> Settings:
    return Settings()
