"""
app/services/feedback_service.py — η σημερινή ανατροφοδότηση: rule engine -> ασφάλεια -> KrikriPresenter.

    γεύματα του παραθύρου (EVALUATION_WINDOW_DAYS) ──► DailyIntake ανά ημέρα ──► EvaluationContext
    ανοιχτά alerts kind=safety ──► SafetySignals(HIGH)                       ──► NutritionRuleEngine.evaluate
    ──► KrikriPresenter.prepare_all ──► μόνο τα κείμενα (χωρίς rule_id, status, αριθμούς) στο παιδί (R1)
    ──► feedback_record: engine.audit_record() (με τα research_values) + presenter audit, ΜΟΝΟ στη βάση

Χτίσιμο του EvaluationContext:
  - UserProfile: φύλο, ηλικία = ηλικία εγγραφής + ολόκληρα έτη από την εγγραφή, weight_kg=None (βιομετρικά στο
    χαρτί: η πρωτεΐνη δίνει insufficient_data — ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ).
  - MealEntry με logged_at = eaten_on στις 12:00: το rule_engine/evaluation.py ομαδοποιεί με logged_at.date().
  - is_complete από το day_status. Ημέρα με τρόφιμο που δεν υπάρχει πια στον πίνακα: όχι πλήρης (άγνωστο, όχι μηδέν).
  - data_versions = sha256 των CSV (πίνακας τροφίμων, συνώνυμα, efsa_drv, food_groups, display_food_groups).
Ασφάλεια: όσο υπάρχει alert με kind=safety και status ≠ closed, καμία ανατροφοδότηση πρόσληψης δεν φτάνει στο παιδί
(ΠΡΟΣΧΕΔΙΟ, έγκριση παιδίατρου). Τα alerts kind=operational δεν επηρεάζουν.

Το engine τρέχει σε ΚΑΘΕ αίτημα, και το alert είναι η τελευταία ανάγνωση της βάσης: ούτε αποθηκευμένο κείμενο Krikri
ούτε παλιό feedback_record εμφανίζεται με ανοιχτό safety alert.

Krikri (docs/decisions/2026-12-01_krikri_presenter_async.txt): το αίτημα ΔΕΝ περιμένει ποτέ το LLM.
  - Υπάρχει σημερινό κείμενο Krikri που πέρασε τον validator, για το ίδιο message_key: αυτό εμφανίζεται.
  - Αλλιώς εμφανίζεται το σταθερό κείμενο και, μετά το commit, ξεκινά παραγωγή στο παρασκήνιο (presenter.jobs).
  - Κάθε αποτέλεσμα γράφει μία γραμμή feedback_generation στο audit (hashes, όχι κείμενα). Από αυτές μετρούν οι
    προσπάθειες (αντέχουν σε επανεκκίνηση): έως PRESENTER_MAX_ATTEMPTS ανά (παιδί, ημέρα, message_key), με διάστημα
    PRESENTER_RETRY_INTERVAL_SECONDS. Το busy δεν μετρά στο όριο (το LLM δεν κλήθηκε). Η απόρριψη από τον validator
    είναι τελική για τη μέρα: με ίδιο prompt, seed και temperature αναμένεται το ίδιο κείμενο.
  - Το κείμενο μπαίνει στο feedback_record που ζήτησε την παραγωγή, ως presented[i]["generated"]: ΔΕΝ σημαίνει ότι
    εμφανίστηκε. Όταν εμφανιστεί, γράφεται νέο feedback_record. Τα shown_text / source δεν αλλάζουν ποτέ εκ των υστέρων.

Επαναχρησιμοποίηση: το τελευταίο σημερινό feedback_record μένει αν από τότε δεν άλλαξαν γεύματα, ημέρες, alerts ή
εκδόσεις δεδομένων ΚΑΙ τα μηνύματα (message_key, κείμενο) είναι ίδια με όσα εμφανίζονται τώρα. Το audit
feedback_presented γράφει σε κάθε αίτημα τι εμφανίστηκε (source, reason, hash).
"""
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ai_pipeline.presentation.krikri_presenter import KrikriPresenter, PresentedMessage
from rule_engine.engine import NutritionRuleEngine
from rule_engine.evaluation import daily_nutrient_totals
from rule_engine.models import EvaluationContext, MealEntry, MealItem as EngineMealItem, MealSource, ReferenceValue, \
    Sex, UserProfile
from rule_engine.safety_rules import RiskLevel, SafetySignals

from app.config import Settings
from app.core import audit
from app.core.clock import aware, local_today
from app.db.models import Alert, AuditLog, DayStatus, FeedbackRecord, Meal, MealItem, Participant
from app.db.models.enums import AlertKind, AlertStatus
from app.db.session import make_sessionmaker
from app.services.food_catalog import FoodCatalog

MEAL_TIME = time(12, 0)    # βλ. docstring: η ημερομηνία του γεύματος είναι αυτή που μετρά
GENERATION_EVENT = "feedback_generation"
gen_log = logging.getLogger("pyramid.feedback")
# Από το PresentedMessage.audit() στο audit_log: hashes, κωδικοί και εκδόσεις. ΠΟΤΕ κείμενο (shown_text).
GENERATION_FIELDS = ("rule_id", "rule_version", "template_used", "llm_model", "llm_prompt_hash", "llm_output_hashes",
                     "llm_failures", "llm_error", "latency_s", "presenter_version", "prompt_version",
                     "validator_version", "lexicon_versions")


@dataclass(frozen=True)
class FeedbackView:
    messages: list[tuple[uuid.UUID, str]]
    food_groups_today: list[str]
    record_id: Optional[uuid.UUID]
    reused: bool
    # Για τα διαγνωστικά: ανά μήνυμα source (llm | approved | template | none) και reason (pending, no_client, not_approved, timeout, validator…)
    status: tuple[dict, ...] = ()


def age_years(participant: Participant, today: date) -> int:
    e = participant.enrollment_date
    years = today.year - e.year - ((today.month, today.day) < (e.month, e.day))
    return participant.age_years_at_enrollment + max(0, years)


def _message_id(record_id: uuid.UUID, index: int) -> uuid.UUID:
    return uuid.uuid5(record_id, str(index))


def _open_safety_alert(db: Session, participant_id: uuid.UUID) -> Optional[Alert]:
    """Ανοιχτό safety alert που κρατά την ανατροφοδότηση: κάθε high (και κάθε χειροκίνητο) από την αρχή· ένα
    αυτόματο medium μόνο αφού το κλιμακώσει άνθρωπος (Απόφαση 2026-12-13, σημείο 2)."""
    return db.scalar(select(Alert).where(Alert.participant_id == participant_id, Alert.kind == AlertKind.SAFETY.value,
                                         Alert.status != AlertStatus.CLOSED.value, Alert.blocks_feedback.is_(True))
                     .order_by(Alert.created_at.desc()).limit(1))


def _last_change(db: Session, participant_id: uuid.UUID, start: date, end: date) -> Optional[datetime]:
    in_window = (Meal.participant_id == participant_id, Meal.eaten_on >= start, Meal.eaten_on <= end)
    candidates = [
        db.scalar(select(func.max(Meal.created_at)).where(*in_window)),
        db.scalar(select(func.max(Meal.deleted_at)).where(*in_window)),
        db.scalar(select(func.max(MealItem.deleted_at)).join(Meal, MealItem.meal_id == Meal.id).where(*in_window)),
        db.scalar(select(func.max(DayStatus.completed_at)).where(
            DayStatus.participant_id == participant_id, DayStatus.day >= start, DayStatus.day <= end)),
        db.scalar(select(func.max(Alert.updated_at)).where(Alert.participant_id == participant_id)),
        db.scalar(select(func.max(Alert.created_at)).where(Alert.participant_id == participant_id)),
    ]
    stamps = [aware(c) for c in candidates if c is not None]
    return max(stamps) if stamps else None


def _food_groups_today(meals: list[Meal], catalog: FoodCatalog, today: date) -> list[str]:
    """Μόνο ομάδες με shown=true (display_food_groups.csv), στη σειρά εμφάνισης."""
    return catalog.shown_groups(f.food_group for m in meals if m.eaten_on == today for i in m.items
                                if (f := catalog.get(i.food_id)) is not None)


def _view_from_record(record: FeedbackRecord, groups: list[str], reused: bool) -> FeedbackView:
    msgs = [(_message_id(record.id, n), p["shown_text"]) for n, p in enumerate(record.presented) if p.get("shown_text")]
    status = tuple({"message_key": p.get("message_key"), "source": "llm" if p.get("generated") else p.get("source"),
                    "reason": None if p.get("generated") else p.get("reason")}
                   for p in record.presented if p.get("shown_text") or p.get("generated"))
    return FeedbackView(msgs, groups, record.id, reused, status)


def build_context(participant: Participant, meals: list[Meal], completed: set[date], catalog: FoodCatalog,
                  references: tuple[ReferenceValue, ...], today: date, window_days: int) -> EvaluationContext:
    pid = str(participant.id)
    days_in_window = [today - timedelta(days=k) for k in range(window_days)]
    foods = catalog.food_items()
    entries, unknown_days = [], set()
    for m in meals:
        items = tuple(EngineMealItem(i.food_id, i.grams, user_confirmed=True) for i in m.items if i.food_id in foods)
        if len(items) != len(m.items):
            unknown_days.add(m.eaten_on)
        entries.append(MealEntry(str(m.id), pid, datetime.combine(m.eaten_on, MEAL_TIME), MealSource(m.source), items))
    days = tuple(daily_nutrient_totals(entries, foods, d, d in completed and d not in unknown_days)
                 for d in sorted(days_in_window))
    profile = UserProfile(pid, Sex(participant.sex), age_years(participant, today), weight_kg=None)
    return EvaluationContext(profile, today, days, references)


# ------------------------------------------------------------------ παραγωγή με Krikri στο παρασκήνιο

def _attempts(db: Session, participant_id: uuid.UUID, day: date) -> dict[str, list[AuditLog]]:
    """message_key -> τα αποτελέσματα παραγωγής της ημέρας, με τη σειρά που γράφτηκαν."""
    out: dict[str, list[AuditLog]] = {}
    for row in db.scalars(select(AuditLog).where(
            AuditLog.participant_id == participant_id, AuditLog.event == GENERATION_EVENT,
            AuditLog.payload["as_of"].as_string() == day.isoformat()).order_by(AuditLog.id)):
        out.setdefault(row.payload["message_key"], []).append(row)
    return out


def _retry_blocked(rows: list[AuditLog], settings: Settings, now: datetime) -> Optional[str]:
    """None: επιτρέπεται (νέα) προσπάθεια. Αλλιώς ο λόγος που μένει, τώρα ή για όλη τη μέρα, το σταθερό κείμενο."""
    if not rows:
        return None
    outcomes = [r.payload["outcome"] for r in rows]
    if "validator" in outcomes:
        return "validator"
    if sum(o != "busy" for o in outcomes) >= settings.PRESENTER_MAX_ATTEMPTS:
        return outcomes[-1]
    if now - aware(rows[-1].ts) < timedelta(seconds=settings.PRESENTER_RETRY_INTERVAL_SECONDS):
        return outcomes[-1]
    return None


def _generated(records: list[FeedbackRecord]) -> dict[str, dict]:
    """message_key -> {text, text_sha256, audit} για τα κείμενα Krikri που πέρασαν τον validator."""
    return {p["message_key"]: p["generated"] for r in records for p in r.presented if p.get("generated")}


def _generation_job(db: Session, presenter: KrikriPresenter, participant_id: uuid.UUID, day: date,
                    record_id: uuid.UUID, ready: PresentedMessage, age: int, seen: int) -> Callable[[], None]:
    """Η δουλειά για ένα μήνυμα, με δικές της σύντομες συνεδρίες. ΚΑΜΙΑ συνεδρία δεν μένει ανοιχτή όσο αργεί το LLM.
    seen: πόσα αποτελέσματα είχε δει το αίτημα. Αν υπάρχουν περισσότερα, άλλη παραγωγή μόλις τελείωσε: καμία νέα."""
    sessions = make_sessionmaker(db.get_bind())
    key = ready.message_key

    def active(s: Session) -> bool:                  # ανάκληση συγκατάθεσης: καμία κλήση και καμία εγγραφή
        return bool(s.scalar(select(Participant.active).where(Participant.id == participant_id)))

    def job() -> None:
        with sessions() as s:
            if (not active(s) or _open_safety_alert(s, participant_id) is not None
                    or len(_attempts(s, participant_id, day).get(key, [])) != seen):
                return
        try:
            message = presenter.present(ready.decision, None, age)      # η ασφάλεια μόλις ελέγχθηκε, και ξανά στο GET
        except Exception as e:                       # να μετρήσει ως προσπάθεια, αλλιώς θα επαναλαμβανόταν χωρίς όριο
            message = replace(ready, reason="error", llm_error=f"unexpected error: {type(e).__name__}")
        entry = message.audit()
        outcome = "llm" if message.source == "llm" else message.reason
        gen_log.log(logging.INFO if outcome == "llm" else logging.WARNING, "feedback_generation", extra={"fields": {
            "message_key": key, "outcome": outcome, "latency_s": entry.get("latency_s"),
            "validator_failures": len(entry.get("llm_failures") or ()),
            "error": str(message.llm_error)[:80] if message.llm_error else None}})       # χωρίς κωδικό παιδιού
        with sessions() as s:
            record = s.get(FeedbackRecord, record_id, with_for_update=True)
            if record is None or not active(s):
                return
            audit.record(s, GENERATION_EVENT, participant_id, as_of=day.isoformat(), message_key=key,
                         feedback_record_id=str(record_id), outcome="llm" if message.source == "llm" else message.reason,
                         **{f: entry[f] for f in GENERATION_FIELDS})
            if message.source == "llm":
                text, sha = entry.pop("shown_text"), entry.pop("shown_text_sha256")
                generated = {"text": text, "text_sha256": sha, "audit": entry}
                record.presented = [{**p, "generated": generated} if p.get("message_key") == key else p
                                    for p in record.presented]           # νέα λίστα: το JSON δεν παρακολουθεί αλλαγές
            s.commit()

    return job


def _messages(entries: list[dict]) -> list[tuple[Optional[str], Optional[str]]]:
    return [(e.get("message_key"), e.get("shown_text")) for e in entries]


def today_feedback(db: Session, settings: Settings, catalog: FoodCatalog, references: tuple[ReferenceValue, ...],
                   presenter: KrikriPresenter, participant: Participant, now: datetime) -> FeedbackView:
    today = local_today(settings.tz, now)
    start = today - timedelta(days=settings.EVALUATION_WINDOW_DAYS - 1)
    meals = list(db.scalars(select(Meal).options(selectinload(Meal.items)).where(
        Meal.participant_id == participant.id, Meal.deleted_at.is_(None), Meal.eaten_on >= start, Meal.eaten_on <= today)))
    groups = _food_groups_today(meals, catalog, today)
    completed = set(db.scalars(select(DayStatus.day).where(
        DayStatus.participant_id == participant.id, DayStatus.completed.is_(True),
        DayStatus.day >= start, DayStatus.day <= today)))
    try:
        ctx = build_context(participant, meals, completed, catalog, references, today, settings.EVALUATION_WINDOW_DAYS)
    except ValueError as e:                      # π.χ. ηλικία εκτός 10-16: καμία ανατροφοδότηση
        audit.record(db, "feedback_unavailable", participant.id, reason=str(e)[:200])
        db.commit()
        return FeedbackView([], groups, None, reused=False)

    # Πρώτα οι προσπάθειες και μετά τα κείμενα: αν μια παραγωγή τελειώσει ανάμεσα, το job βλέπει seen < αποτελέσματα.
    attempts = _attempts(db, participant.id, today)
    records = list(db.scalars(select(FeedbackRecord).where(
        FeedbackRecord.participant_id == participant.id, FeedbackRecord.as_of == today)
        .order_by(FeedbackRecord.created_at)))
    generated = _generated(records)
    changed = _last_change(db, participant.id, start, today)

    alert = _open_safety_alert(db, participant.id)        # η ΤΕΛΕΥΤΑΙΑ ανάγνωση της βάσης πριν από την εμφάνιση
    signals = SafetySignals(RiskLevel.HIGH, alert.category) if alert is not None else None
    result = NutritionRuleEngine(data_versions=catalog.versions).evaluate(ctx, signals)

    shown: list[dict] = []
    reserved: dict[tuple, PresentedMessage] = {}
    try:
        for m in presenter.prepare_all(result):           # ποτέ κλήση στο LLM
            found = generated.get(m.message_key) if m.message_key else None
            if found is not None:
                shown.append({**found["audit"], "shown_text": found["text"], "shown_text_sha256": found["text_sha256"]})
                continue
            if m.reason == "pending":
                job_key = (participant.id, today, m.message_key)
                if not presenter.jobs.is_pending(job_key):
                    reason = _retry_blocked(attempts.get(m.message_key, []), settings, now)
                    if reason is None:
                        reason = presenter.jobs.reserve(job_key, settings.PRESENTER_MAX_PENDING)
                        if reason == "reserved":
                            reserved[job_key] = m
                            reason = "pending"
                    m = replace(m, reason=reason)
            shown.append(m.audit())

        record = records[-1] if records else None
        reused = (record is not None and record.engine_audit.get("data_versions") == catalog.versions
                  and (changed is None or aware(record.created_at) >= changed)
                  and _messages(record.presented) == _messages(shown))
        extra = {}
        if not reused:
            record = FeedbackRecord(participant_id=participant.id, as_of=today, engine_audit=result.audit_record(),
                                    presented=shown)
            db.add(record)
            db.flush()
            extra = {"n_messages": sum(1 for e in shown if e["shown_text"]), "safety_suppressed": result.safety.suppress}
        audit.record(db, "feedback_presented", participant.id, feedback_record_id=str(record.id), reused=reused,
                     shown=[{"message_key": e["message_key"], "source": e["source"], "reason": e["reason"],
                             "text_sha256": e["shown_text_sha256"]} for e in shown], **extra)
        jobs = {k: _generation_job(db, presenter, participant.id, today, record.id, m, ctx.profile.age_years,
                                   len(attempts.get(m.message_key, []))) for k, m in reserved.items()}
        view = _view_from_record(record, groups, reused)
        db.commit()
    except BaseException:
        for job_key in reserved:
            presenter.jobs.release(job_key)
        raise
    for job_key, job in jobs.items():                     # μετά το commit: η δουλειά βρίσκει το feedback_record
        presenter.jobs.start(job_key, job)
    return view
