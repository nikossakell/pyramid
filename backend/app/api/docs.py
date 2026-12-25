"""
app/api/docs.py — Swagger UI (/docs) και OpenAPI (/openapi.json), για δοκιμή του API.

Open only outside production (Settings.docs_enabled; API_DOCS=true in production: the app does not start). Not routed
through Nginx (which serves the PWA at /): run the backend directly (backend/README.md). The Swagger UI files load from
FastAPI's CDN (cdn.jsdelivr.net), so /docs needs an internet connection.
"""
import uuid

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.config import Settings
from app.core.clock import local_today

APP_VERSION = "0.4.0"

DESCRIPTION = """
API του **PYRAMID** (διπλωματική ΑΠΘ): καταγραφή γευμάτων για παιδιά 10–16 ετών, πιλοτική μελέτη 12 εβδομάδων.

### Δοκιμή σε πέντε βήματα (ανάπτυξη)
1. `make db-up && make migrate && make seed` (PostgreSQL με τους πραγματικούς πίνακες τροφίμων), backend με
   `ENVIRONMENT=development`, και `python scripts/create_participant.py --sex F --age-years 12 --arm intervention`:
   τυπώνει το **κλειδί πρόσβασης** μία φορά. Λογαριασμός κονσόλας: `make staff-create LABEL=pi ROLE=pi` (κλειδί + TOTP).
2. `POST /api/v1/auth/login` με το κλειδί ενός παιδιού → αντιγράψτε το `access_token`.
3. **Authorize** → `ChildJWT`: επικολλήστε το token (μένει αποθηκευμένο στη σελίδα).
4. Δοκιμάστε: `/me` → `/food-groups` → `/foods/search?q=φακ` (ή `?group=legumes`) → `/meals/text` (ή `/meals/photo` με
   raw JPEG, αν είναι ρυθμισμένα τα μοντέλα: αλλιώς `503`) → `/meals/confirm` (δεύτερο Execute με το ίδιο σώμα:
   `200`, `created: false`) → `/days/{day}/complete` → `/feedback/today` → `/cards`.
5. Ερευνητής (από `ADMIN_ALLOWED_CIDRS`): `POST /api/v1/auth/login` με το κλειδί προσωπικού → `mfa_token` →
   `POST /api/v1/auth/staff/totp` με τον κωδικό → **Authorize** → `AdminJWT` → `/admin/alerts`, `/admin/system-status` κ.λπ.

### Κανόνες που φαίνονται στο API
- **R1:** καμία αριθμητική τιμή θρεπτικού, γραμμαρίων ή ποσοστού σε απάντηση προς το παιδί.
- **R3:** οι προτάσεις φωτογραφίας/κειμένου δεν αποθηκεύονται· μόνο το `/meals/confirm`.
- **R4:** φωτογραφία ως raw `image/jpeg` (όχι multipart), μόνο στη RAM· κάθε απόρριψη: ίδιο `422 {"rejected": true}`.
  Μετά από 5 απορρίψεις η φωτογραφία αναστέλλεται (403). Χωρίς φορτωμένα μοντέλα: `503` (όχι απόρριψη).
- Ομάδα ελέγχου: `403 not_yet_available` μέχρι το `CONTROL_ACCESS_FROM`. Ομάδα παρέμβασης μετά το τέλος της μελέτης
  (`STUDY_DURATION_DAYS` από την εγγραφή): `403 {"study_ended": true}` στο login και σε κάθε αίτημα.
- Login: μετά από πολλές αποτυχίες `429` με header `Retry-After` (δευτερόλεπτα).

Τρόφιμα: Ciqual 2025 (ANSES), CoFID 2021 και USDA FoodData Central (`data/sources.csv`)· μερίδες από τον Εθνικό Διατροφικό Οδηγό (ΠΡΟΣΧΕΔΙΟ).
"""

TAGS = [
    {"name": "health", "description": "Χωρίς token."},
    {"name": "auth", "description": "Κλειδί πρόσβασης → JWT. Κλειδί προσωπικού → δεύτερο βήμα με TOTP. Δεν υπάρχει "
                                    "εγγραφή μέσω API (scripts/create_participant.py, scripts/staff.py)."},
    {"name": "me", "description": "Μόνο ομάδα, avatar και κατάσταση φωτογραφίας (available | suspended | unavailable)."},
    {"name": "foods", "description": "Αναζήτηση στον πίνακα τροφίμων και ομάδες εμφάνισης (χωρίς θρεπτικά)."},
    {"name": "meals", "description": "Προτάσεις από φωτογραφία/κείμενο (δεν αποθηκεύονται) και επιβεβαιωμένα γεύματα "
                                      "(idempotent με client_meal_id)."},
    {"name": "days", "description": "Πλήρεις ημέρες (μετρούν στη συνήθη πρόσληψη): δήλωση του παιδιού και λίστα ανά ημέρα."},
    {"name": "feedback", "description": "Rule engine + KrikriPresenter + ασφάλεια. Μόνο κείμενα, χωρίς αριθμούς."},
    {"name": "cards", "description": "Πακέτα καρτών της νυχτερινής εργασίας (python -m app.jobs.daily_card_drops)."},
    {"name": "ask", "description": "Βοηθός (5.2): ερωτήσεις στη βάση γνώσης με το Krikri. 501 με ASK_ENABLED=false."},
    {"name": "admin", "description": "Κονσόλα ερευνητή (token κονσόλας: κλειδί προσωπικού + TOTP· μόνο από το ADMIN_ALLOWED_CIDRS). "
                                     "Ρόλοι: oncall = alerts + κατάσταση συστήματος, pi = όλα. Χωρίς γεύματα ή κείμενα παιδιών."},
    {"name": "diagnostics", "description": "Μόνο ανάπτυξη (DIAGNOSTICS=true, ποτέ σε production): κατάσταση ανά κομμάτι."},
]

SWAGGER_UI_PARAMETERS = {
    "persistAuthorization": True,     # το token μένει μετά από ανανέωση της σελίδας
    "displayRequestDuration": True,
    "tryItOutEnabled": True,
    "docExpansion": "list",
    "defaultModelsExpandDepth": -1,
    "filter": True,
}

CONFIRM_PATH = "/api/v1/meals/confirm"


def install_openapi(app: FastAPI, settings: Settings) -> None:
    """OpenAPI με την περιγραφή του API· τα παραδείγματα του /meals/confirm παίρνουν τη σημερινή ημερομηνία και νέο
    client_meal_id, ώστε να εκτελούνται όπως είναι."""
    def openapi() -> dict:
        if app.openapi_schema is None:
            app.openapi_schema = get_openapi(title=app.title, version=app.version, description=app.description,
                                             routes=app.routes, tags=TAGS)
        today = local_today(settings.tz, app.state.clock()).isoformat()
        examples = (app.openapi_schema["paths"].get(CONFIRM_PATH, {}).get("post", {}).get("requestBody", {})
                    .get("content", {}).get("application/json", {}).get("examples", {}))
        for ex in examples.values():
            ex["value"]["eaten_on"] = today
            ex["value"]["client_meal_id"] = str(uuid.uuid4())      # νέο γεύμα σε κάθε φόρτωση της σελίδας
        return app.openapi_schema
    app.openapi = openapi
