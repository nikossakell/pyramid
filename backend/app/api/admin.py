"""
/admin — κονσόλα ερευνητή (docs/admin_console.md). Token κονσόλας (κλειδί προσωπικού + TOTP, aud=admin) και IP στο
ADMIN_ALLOWED_CIDRS· ρόλοι: oncall = alerts + κατάσταση συστήματος, pi = όλα (app/dependencies.py).

ΣΗΜΑΝΤΙΚΟ: ο Nginx επιτρέπει το /api/v1/admin/ ΜΟΝΟ από το VPN του ΑΠΘ (nginx/sites-available/pyramid.conf)· ο έλεγχος
IP του backend είναι δεύτερο επίπεδο. Καμία απάντηση δεν περιέχει γεύματα, συνομιλίες ή εξόδους μοντέλου· μόνο
κωδικούς, κατηγορίες, καταστάσεις. Εξαίρεση: το GET /alerts/{id} δείχνει τα μηνύματα που το ίδιο το παιδί έστειλε στην
ομάδα (help_messages, Απόφαση 2026-12-14), με audit «help_messages_viewed». Κάθε ενέργεια γράφει στο audit το
staff_id (λογοδοσία), που δεν εμφανίζεται στην κονσόλα.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func, select

from app.core import audit
from app.core.clock import aware
from app.db.models import Alert, Participant, Withdrawal
from app.db.models.enums import AlertSeverity, AlertStatus
from app.dependencies import AnyStaff, DbDep, NowDep, OptionalCatalogDep, PiStaff, SettingsDep, get_current_staff
from app.schemas.admin import (AlertDetailOut, AlertEventOut, AlertOut, HelpMessageOut, AlertStatusUpdate, DeactivatedOut, ParticipantOut,
                               PhotoSuspensionOut, StaffMeOut, SuspensionLiftedOut, SystemStatusOut, WithdrawalOut)
from app.services import alert_service, help_messages
from app.services.auth_service import study_ended
from app.services.system_status import system_status

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(get_current_staff)])


@router.get("/me", response_model=StaffMeOut, summary="Ο λογαριασμός της κονσόλας: label και ρόλος")
def me(staff: AnyStaff):
    return StaffMeOut(label=staff.label, role=staff.role)


@router.get("/alerts", response_model=list[AlertOut],
            summary="Λίστα alerts (κωδικός, κατηγορία, προτεραιότητα, κατάσταση)· φίλτρα και σελίδες (X-Total-Count)")
def list_alerts(response: Response, db: DbDep, staff: AnyStaff, status: Optional[AlertStatus] = Query(None),
                severity: Optional[AlertSeverity] = Query(None),
                category: Optional[str] = Query(None, pattern=r"^[a-z][a-z0-9_]{0,63}$"),
                limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    filters = []
    if status is not None:
        filters.append(Alert.status == status.value)
    if severity is not None:
        filters.append(Alert.severity == severity.value)
    if category is not None:
        filters.append(Alert.category == category)
    response.headers["X-Total-Count"] = str(db.scalar(select(func.count()).select_from(Alert).where(*filters)) or 0)
    alerts = list(db.scalars(select(Alert).where(*filters).order_by(Alert.created_at.desc(), Alert.id)
                             .limit(limit).offset(offset)))
    read = alert_service.read_flags(db, staff.id, alerts)
    helps = help_messages.counts(db, [a.id for a in alerts])
    return [AlertOut.model_validate(a, from_attributes=True).model_copy(
        update={"read": read[a.id], "help_messages_count": helps.get(a.id, 0)}) for a in alerts]


@router.get("/alerts/{alert_id}", response_model=AlertDetailOut,
            summary="Ένα alert με το χρονολόγιό του και τα μηνύματα του παιδιού προς την ομάδα· το σημειώνει αναγνωσμένο")
def get_alert(alert_id: uuid.UUID, db: DbDep, now: NowDep, staff: AnyStaff):
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(404, "not_found")
    events = [AlertEventOut(event=e.event, from_status=e.from_status, to_status=e.to_status, at=e.at,
                            actor_role=e.actor_role, count=e.count)
              for e in alert_service.events_of(db, alert)]
    messages = [HelpMessageOut(at=m.created_at, text=m.text) for m in help_messages.alert_messages(db, alert)]
    if messages:                       # ποιος διάβασε κείμενο παιδιού (λογοδοσία)· ποτέ το κείμενο στο audit
        audit.record(db, "help_messages_viewed", alert.participant_id, alert_id=str(alert.id),
                     staff_id=str(staff.id), count=len(messages))
    alert_service.mark_read(db, alert, staff.id, now)       # το άνοιξε: αναγνωσμένο (όπως στο email)
    db.commit()
    out = AlertOut.model_validate(alert, from_attributes=True).model_dump() | {"read": True,
                                                                               "help_messages_count": len(messages)}
    return AlertDetailOut(**out, events=events, help_messages=messages)


@router.post("/alerts/{alert_id}/unread", status_code=204, response_class=Response,
             summary="Σήμανση ως μη αναγνωσμένο (μόνο για τον λογαριασμό που το ζητά)")
def mark_alert_unread(alert_id: uuid.UUID, db: DbDep, staff: AnyStaff):
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(404, "not_found")
    alert_service.mark_unread(db, alert, staff.id)
    db.commit()


@router.post("/alerts/{alert_id}/status", response_model=AlertOut,
             summary="Αλλαγή κατάστασης ή/και σημείωσης alert (γράφει γεγονός στο χρονολόγιο)")
def set_alert_status(alert_id: uuid.UUID, body: AlertStatusUpdate, db: DbDep, now: NowDep, staff: AnyStaff):
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(404, "not_found")
    alert_service.set_status(db, alert, body.status, body.note, now, staff_id=staff.id, actor_role=staff.role)
    db.commit()
    db.refresh(alert)
    return alert


@router.post("/alerts/{alert_id}/escalate", response_model=AlertOut,
             summary="Κλιμάκωση: το alert κρατά πλέον την ανατροφοδότηση πρόσληψης του παιδιού (π.χ. αυτόματο medium)")
def escalate_alert(alert_id: uuid.UUID, db: DbDep, now: NowDep, staff: AnyStaff):
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(404, "not_found")
    if alert.status == AlertStatus.CLOSED.value:
        raise HTTPException(409, "alert_closed")
    alert_service.escalate(db, alert, now, staff_id=staff.id, actor_role=staff.role)
    db.commit()
    db.refresh(alert)
    return alert


@router.get("/participants", response_model=list[ParticipantOut],
            summary="Συμμετέχοντες: κωδικός, ομάδα, ενεργός, εγγραφή, τέλος μελέτης, αναστολή φωτογραφίας")
def list_participants(db: DbDep, settings: SettingsDep, now: NowDep, staff: PiStaff):
    out = []
    for p in db.scalars(select(Participant).order_by(Participant.enrollment_date, Participant.created_at, Participant.id)):
        until = aware(p.photo_suspended_until)
        out.append(ParticipantOut(participant_id=p.id, arm=p.arm, active=p.active, enrolled_on=p.enrollment_date,
                                  study_ended=study_ended(p, settings, now),
                                  photo_suspended_until=until if until is not None and until > now else None))
    return out


@router.get("/system-status", response_model=SystemStatusOut,
            summary="Εκδόσεις δεδομένων/μοντέλων και κατάσταση υπηρεσιών (χωρίς δεδομένα συμμετεχόντων)")
def get_system_status(request: Request, db: DbDep, settings: SettingsDep, catalog: OptionalCatalogDep, staff: AnyStaff):
    state = request.app.state
    return system_status(db, settings, catalog, state.photo_pipeline, state.llm_probe, request.app.version)


@router.post("/participants/{participant_id}/deactivate", response_model=DeactivatedOut,
             summary="Ανάκληση συγκατάθεσης: active=false και ακύρωση όλων των tokens")
def deactivate(participant_id: uuid.UUID, db: DbDep, staff: PiStaff):
    p = db.get(Participant, participant_id)
    if p is None:
        raise HTTPException(404, "not_found")
    p.active = False
    p.token_version += 1
    audit.record(db, "participant_deactivated", p.id, staff_id=str(staff.id))
    db.commit()
    return DeactivatedOut(participant_id=p.id, active=False)


@router.get("/photo-suspensions", response_model=list[PhotoSuspensionOut],
            summary="Τρέχουσες αναστολές φωτογραφίας (κωδικός, έως πότε, πλήθος απορρίψεων)")
def photo_suspensions(db: DbDep, now: NowDep, staff: PiStaff):
    out = []
    for p in db.scalars(select(Participant).where(Participant.photo_suspended_until.is_not(None))):
        until = aware(p.photo_suspended_until)
        if until is None or until <= now:
            continue
        last = audit.latest_for_endpoint(db, "photo_suspended", p.id)    # ΜΟΝΟ αυτό· ποτέ photo_rejected (DPIA)
        out.append(PhotoSuspensionOut(participant_id=p.id, suspended_until=until,
                                      n_rejections=(last.payload or {}).get("n_rejections", 0) if last else 0))
    return sorted(out, key=lambda x: x.suspended_until)


@router.post("/photo-suspensions/{participant_id}/lift", response_model=SuspensionLiftedOut,
             summary="Άρση αναστολής φωτογραφίας (μόνο pi): το μέτρημα απορρίψεων ξεκινά από τώρα")
def lift_suspension(participant_id: uuid.UUID, db: DbDep, now: NowDep, staff: PiStaff):
    p = db.get(Participant, participant_id)
    until = aware(p.photo_suspended_until) if p is not None else None
    if p is None or until is None or until <= now:
        raise HTTPException(404, "not_suspended")
    # Λήξη ΤΩΡΑ (όχι NULL): το suggestion_service μετρά τις απορρίψεις μόνο μετά το τέλος της αναστολής, άρα οι παλιές
    # δεν την ξαναφέρνουν με την επόμενη απόρριψη.
    p.photo_suspended_until = now
    audit.record(db, "photo_suspension_lifted", p.id, staff_id=str(staff.id))
    db.commit()
    return SuspensionLiftedOut(participant_id=p.id)


@router.get("/withdrawals", response_model=list[WithdrawalOut],
            summary="Ανακλήσεις συγκατάθεσης από την εφαρμογή: κωδικός και ημερομηνία (για την καταστροφή της αντιστοίχισης "
                    "ονόματος ↔ κωδικού και των εντύπων από τον Κύριο Ερευνητή)")
def withdrawals(db: DbDep, staff: PiStaff):
    rows = [WithdrawalOut(participant_id=w.participant_id, withdrawn_at=w.withdrawn_at)
            for w in db.scalars(select(Withdrawal).order_by(Withdrawal.withdrawn_at, Withdrawal.participant_id))]
    audit.record(db, "withdrawals_viewed", None, staff_id=str(staff.id), rows=len(rows))
    db.commit()
    return rows
