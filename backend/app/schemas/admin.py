"""app/schemas/admin.py — admin: ΜΟΝΟ κωδικοί, κατηγορίες, καταστάσεις, ημερομηνίες. Ποτέ γεύματα, συνομιλίες ή έξοδοι
μοντέλου. Η μόνη εξαίρεση: HelpMessageOut, το μήνυμα που το ίδιο το παιδί έστειλε στην ομάδα (Απόφαση 2026-12-14),
μόνο στη σελίδα ενός alert."""
import uuid
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.clock import aware

from app.db.models.alert import MAX_NOTE_CHARS
from app.db.models.enums import (ActorRole, AlertEventType, AlertKind, AlertSeverity, AlertSource, AlertStatus, Arm,
                                 JobStatus, StaffRole)


class AlertOut(BaseModel):
    id: uuid.UUID
    participant_id: Optional[uuid.UUID]       # null: ο συμμετέχων ανακάλεσε τη συγκατάθεση (το alert μένει)
    kind: AlertKind
    category: str
    severity: AlertSeverity
    source: AlertSource                       # manual (CLI) | auto (έλεγχος κινδύνου)
    blocks_feedback: bool                     # κρατά την ανατροφοδότηση πρόσληψης όσο είναι ανοιχτό
    status: AlertStatus
    note: Optional[str]
    created_at: datetime
    updated_at: datetime
    read: bool = False                        # ο λογαριασμός της κονσόλας το άνοιξε μετά την τελευταία δραστηριότητα
    help_messages_count: int = 0              # μηνύματα του παιδιού προς την ομάδα (μόνο πλήθος· κείμενο μόνο στο A02)

    @field_validator("created_at", "updated_at")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:       # το SQLite δεν κρατά ζώνη: πάντα UTC με offset στην έξοδο
        return aware(v)


class AlertEventOut(BaseModel):
    """Γεγονός του χρονολογίου (A02). Χωρίς το κείμενο της σημείωσης και χωρίς label ή όνομα: μόνο ρόλος."""
    event: AlertEventType
    from_status: Optional[AlertStatus]
    to_status: Optional[AlertStatus]
    at: datetime
    actor_role: Optional[ActorRole]           # pi | oncall | system· null: CLI ή γεγονός πριν τη μετάβαση 010
    count: Optional[int]                      # μόνο repeat_signal: σήματα συνολικά

    @field_validator("at")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return aware(v)


class HelpMessageOut(BaseModel):
    """Μήνυμα που έστειλε το παιδί στην ομάδα (POST /me/help-message). Audit «help_messages_viewed» σε κάθε ανάγνωση."""
    at: datetime
    text: str

    @field_validator("at")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return aware(v)


class AlertDetailOut(AlertOut):
    events: list[AlertEventOut]               # από το παλαιότερο· κενό για alerts πριν από τη μετάβαση 004
    help_messages: list[HelpMessageOut] = []  # από το παλαιότερο


class AlertStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={
        "examples": [{"status": "in_progress", "note": "ενημερώθηκε ο παιδίατρος"}]})
    status: Literal["in_progress", "closed"]   # «Ανέλαβα» / «Κλείσιμο»· ένα alert δεν ξαναγίνεται «new»
    note: Optional[str] = Field(None, max_length=MAX_NOTE_CHARS)   # σημείωση ερευνητή, ΟΧΙ κείμενο παιδιού


class DeactivatedOut(BaseModel):
    participant_id: uuid.UUID
    active: bool


class WithdrawalOut(BaseModel):
    """Ανάκληση από την εφαρμογή: ΜΟΝΟ κωδικός και χρονοσφραγίδα. Τίποτα άλλο δεν έχει μείνει για τον συμμετέχοντα."""
    participant_id: uuid.UUID
    withdrawn_at: datetime

    @field_validator("withdrawn_at")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return aware(v)


class PhotoSuspensionOut(BaseModel):
    participant_id: uuid.UUID
    suspended_until: datetime
    n_rejections: int


class SuspensionLiftedOut(BaseModel):
    participant_id: uuid.UUID
    photo_suspended_until: None = None


class ParticipantOut(BaseModel):
    """Λίστα συμμετεχόντων (A04): μόνο κωδικός και κατάσταση. Τίποτα για γεύματα, κείμενα, φύλο ή ηλικία."""
    participant_id: uuid.UUID
    arm: Arm
    active: bool
    enrolled_on: date
    study_ended: bool                         # ομάδα παρέμβασης μετά το STUDY_DURATION_DAYS (και POST_STUDY_ACCESS=false)
    photo_suspended_until: Optional[datetime]   # μόνο αν η αναστολή ισχύει τώρα


class ModelVersionsOut(BaseModel):
    llm: Optional[str]
    nsfw: Optional[str]
    face: Optional[str]
    food_gate: Optional[str]
    recognizer: Optional[str]


class VersionsOut(BaseModel):
    app: Optional[str]
    data_versions: dict[str, str]             # όνομα CSV -> sha256
    rag_sources_sha256: Optional[str]
    prompt_version: str
    presenter_version: str
    models: ModelVersionsOut


class LastJobOut(BaseModel):
    day: Optional[date]
    run_at: datetime
    finished_at: Optional[datetime]
    status: JobStatus
    drops: Optional[int]


class ServicesOut(BaseModel):
    db: Literal["ok", "unavailable"]
    llm: Literal["ok", "unavailable", "not_configured"]
    photo_pipeline: Literal["available", "unavailable"]
    last_card_job: Optional[LastJobOut]       # null: η εργασία δεν έχει τρέξει ποτέ


ComponentKind = Literal["real", "missing"]


class PhotoComponentsOut(BaseModel):
    """Ποιο component της φωτογραφίας είναι πραγματικό ή λείπει (PHOTO_CONTENT_FILTER / PHOTO_RECOGNIZER)."""
    nsfw: ComponentKind
    face: ComponentKind
    food_gate: ComponentKind
    recognizer: ComponentKind


class FoodsOut(BaseModel):
    """Food tables: rows in foods, foods the app can log (all three portions), foods left out."""
    rows: int
    loggable: int
    excluded: int


class DatasetVersionOut(BaseModel):
    """One loaded food CSV (make seed): table, file, sha256, rows, when."""
    table_name: str
    file_name: str
    sha256: str
    rows: int
    loaded_at: datetime


class JobRunOut(BaseModel):
    job: str
    day: Optional[date]
    run_at: datetime
    finished_at: Optional[datetime]
    status: JobStatus
    count: Optional[int]

    @field_validator("run_at", "finished_at")
    @classmethod
    def _utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        return aware(v)


class AlertEmailOut(BaseModel):
    """Outbox των email: μόνο πλήθη (χωρίς παραλήπτες, περιεχόμενο ή σφάλματα του server)."""
    enabled: bool
    pending: int
    retrying: int
    failed: int


class RiskOut(BaseModel):
    auto_alerts_enabled: bool
    lexicon_version: str
    medium_threshold: int
    medium_window_days: int


class StaffMeOut(BaseModel):
    label: str
    role: StaffRole


class SystemStatusOut(BaseModel):
    """Κατάσταση συστήματος (A03). Κανένα δεδομένο συμμετέχοντα, κανένα URL ή μυστικό."""
    jobs: list[JobRunOut]
    alert_email: Optional[AlertEmailOut]      # null: η βάση δεν απαντά
    risk: RiskOut
    photo_components: PhotoComponentsOut
    versions: VersionsOut
    services: ServicesOut
    foods: "FoodsOut"
    dataset_versions: list["DatasetVersionOut"]
