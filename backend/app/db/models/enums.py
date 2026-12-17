"""
app/db/models/enums.py — οι επιτρεπτές τιμές των στηλών-κειμένων. Αποθηκεύονται ως κείμενο με CHECK constraint
(ίδιο σχήμα σε SQLite και PostgreSQL, χωρίς native ENUM types στις μεταβάσεις).
"""
from enum import Enum

from rule_engine.models import MealSource as _EngineMealSource


class Arm(str, Enum):
    INTERVENTION = "intervention"
    CONTROL = "control"


class Sex(str, Enum):           # ίδιες τιμές με rule_engine.models.Sex
    MALE = "M"
    FEMALE = "F"


class MealSlot(str, Enum):
    BREAKFAST = "breakfast"
    MORNING_SNACK = "morning_snack"
    LUNCH = "lunch"
    AFTERNOON_SNACK = "afternoon_snack"
    DINNER = "dinner"
    SNACK = "snack"


MealSource = _EngineMealSource   # camera | text | manual (ίδιος τύπος με τον rule engine)


class Portion(str, Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class CompletedBy(str, Enum):
    CHILD = "child"                # δήλωση του παιδιού (POST /days/{day}/complete)· υπερισχύει
    AUTO = "auto"                  # νυχτερινή εργασία, μόνο με COMPLETE_DAY_MODE=auto


class CardTier(str, Enum):
    COMMON = "common"
    RARE = "rare"
    EPIC = "epic"


class AlertKind(str, Enum):
    SAFETY = "safety"              # μόνο αυτά (ανοιχτά) κρατούν την ανατροφοδότηση πρόσληψης (/feedback/today)
    OPERATIONAL = "operational"


class AlertStatus(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


class AlertSeverity(str, Enum):
    HIGH = "high"                  # κρατά αμέσως την ανατροφοδότηση πρόσληψης (/feedback/today)
    MEDIUM = "medium"              # αυτόματο: δεν την κρατά, εκτός αν το κλιμακώσει άνθρωπος (escalated)


class AlertSource(str, Enum):
    MANUAL = "manual"              # scripts/create_alert.py
    AUTO = "auto"                  # app/services/risk_alerts.py (RISK_AUTO_ALERTS_ENABLED)


class AlertEventType(str, Enum):
    CREATED = "created"
    STATUS_CHANGED = "status_changed"
    NOTE_UPDATED = "note_updated"      # άλλαξε η σημείωση του ερευνητή· το κείμενό της ΔΕΝ γράφεται στο event
    REPEAT_SIGNAL = "repeat_signal"    # νέο σήμα κινδύνου ενώ το alert είναι ανοιχτό· count = σήματα συνολικά
    ESCALATED = "escalated"            # άνθρωπος έκανε το alert να κρατά την ανατροφοδότηση (medium -> blocking)
    HELP_MESSAGE = "help_message"      # το παιδί έστειλε μήνυμα στην ομάδα (help_messages)· το κείμενο ΟΧΙ εδώ


class ActorRole(str, Enum):
    """Ποιος έκανε την ενέργεια στο χρονολόγιο: μόνο ρόλος, ποτέ label ή όνομα (Απόφαση 2026-12-13, σημείο 4)."""
    PI = "pi"
    ONCALL = "oncall"
    SYSTEM = "system"                  # αυτόματο (έλεγχος κινδύνου)


class StaffRole(str, Enum):
    PI = "pi"                      # Κύριος Ερευνητής: όλη η κονσόλα
    ONCALL = "oncall"              # εφημερεύων: alerts και κατάσταση συστήματος


class NotificationKind(str, Enum):
    NEW = "new"                        # νέο alert
    REMINDER = "reminder"              # alert ακόμα «new» μετά από ALERT_REMIND_HOURS
    DAILY_SUMMARY = "daily_summary"    # πλήθος ανοιχτών alerts, μία φορά την ημέρα (χωρίς alert_id)
    HELP_MESSAGE = "help_message"      # το παιδί έγραψε στην ομάδα (το email ΔΕΝ περιέχει το κείμενο)


class NotificationStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"                  # μετά από ALERT_EMAIL_MAX_ATTEMPTS αποτυχίες
    SKIPPED = "skipped"                # το alert έκλεισε πριν σταλεί το email


class JobStatus(str, Enum):
    RUNNING = "running"
    OK = "ok"
    FAILED = "failed"


def check_in(column: str, enum: type[Enum]) -> str:
    """SQL για CHECK constraint: column IN ('a', 'b', ...)."""
    return f"{column} IN ({', '.join(repr(e.value) for e in enum)})"
