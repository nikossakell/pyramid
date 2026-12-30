"""
app/services/ask_service.py — ο Βοηθός (POST /ask) πάνω από το ai_pipeline/rag/rag_qa.py.

- Φόρτωση: e5 (μόνο από την τοπική cache, καμία κλήση δικτύου) για το δεύτερο δίχτυ κινδύνου, στο πρώτο αίτημα ή στην εκκίνηση
  (RAG_PRELOAD)· το ευρετήριο ChromaDB μόνο με ASK_EFSA_FALLBACK. Αποτυχία φόρτωσης = «μη διαθέσιμος» (503) μέχρι επανεκκίνηση· γράφεται στο log, ποτέ στο παιδί.
- Μήνυμα κινδύνου παίρνει τη σταθερή απάντησή του ΠΑΝΤΑ, και όταν ο Βοηθός δεν φόρτωσε ή απαντά αλλού (urgent_answer).
- Μία ερώτηση τη φορά ανά διεργασία (το μοντέλο τρέχει σειριακά)· δεύτερη ταυτόχρονη = 503 ask_busy, όχι αναμονή.
- Όριο ASK_MAX_PER_DAY ανά παιδί και ημέρα (από το audit «ask»).
- Audit «ask» με κωδικό παιδιού αλλά ΧΩΡΙΣ κείμενο: outcome, μήκος ερώτησης, IDs αποσπασμάτων, ομοιότητα, κωδικοί
  validator, χρόνοι, εκδόσεις. Log «ask» χωρίς κωδικό παιδιού.
"""
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_pipeline.rag.rag_qa import AskResult, RagQA, urgent_answer
from ai_pipeline.safety.risk_net import RiskNet
from ai_pipeline.text.krikri_client import OpenAICompatibleClient

from app.config import Settings
from app.core import audit
from app.core.clock import local_today
from app.db.models import AuditLog, Participant

log = logging.getLogger("pyramid.ask")
ASK_EVENT = "ask"


class AskUnavailable(Exception):
    """Ο Βοηθός δεν μπορεί να δουλέψει (δεν ρυθμίστηκε το LLM, λείπει το ευρετήριο ή το e5)· 503."""


class AskBusy(Exception):
    """Ήδη απαντά σε άλλη ερώτηση· 503 ask_busy (δοκίμασε ξανά)."""


class AskService:
    def __init__(self, settings: Settings, qa_factory=None):
        """qa_factory: για tests (() -> RagQA). Αλλιώς φορτώνει e5 + ευρετήριο + client του Krikri."""
        self.settings = settings
        self._factory = qa_factory or self._build
        self._qa: Optional[RagQA] = None
        self._failed: Optional[str] = None
        self._load_lock = threading.Lock()
        self._busy = threading.Lock()

    # ---- κατάσταση (διαγνωστικά)

    @property
    def state(self) -> str:
        if not self.settings.ASK_ENABLED:
            return "disabled"
        if self._failed:
            return "failed"
        return "ready" if self._qa is not None else "not_loaded"

    @property
    def failure(self) -> Optional[str]:
        return self._failed

    def _build(self) -> RagQA:
        s = self.settings
        if not (s.LLM_BASE_URL and s.LLM_MODEL):
            raise AskUnavailable("llm_not_configured")
        from sentence_transformers import SentenceTransformer           # βαριά εξάρτηση: μόνο εδώ
        from ai_pipeline.rag.embedder import E5_MODEL, E5Embedder
        model = SentenceTransformer(E5_MODEL, revision=s.RAG_E5_REVISION, local_files_only=True)
        embedder = E5Embedder(revision=s.RAG_E5_REVISION, model=model)
        net = RiskNet(embedder, cache_dir=s.RAG_DB_DIR if s.RAG_DB_DIR.is_dir() else None)
        retriever = None
        if s.ASK_EFSA_FALLBACK:
            from ai_pipeline.rag.retriever import Retriever
            retriever = Retriever.from_dir(s.RAG_DB_DIR, embedder, allow_draft=s.RAG_ALLOW_DRAFT)
        client = OpenAICompatibleClient(s.LLM_BASE_URL, s.LLM_MODEL, timeout_s=s.ASK_TIMEOUT_SECONDS)
        return RagQA(retriever, client, top_k=s.ASK_TOP_K, min_similarity=s.ASK_MIN_SIMILARITY, net=net,
                     efsa_fallback=s.ASK_EFSA_FALLBACK)

    def load(self) -> RagQA:
        with self._load_lock:
            if self._qa is not None:
                return self._qa
            if self._failed:
                raise AskUnavailable(self._failed)
            t0 = time.monotonic()
            try:
                self._qa = self._factory()
            except AskUnavailable as e:
                self._failed = str(e)
            except Exception as e:                  # μόνο ο τύπος / σύντομο μήνυμα: μπορεί να έχει διαδρομές
                self._failed = f"{type(e).__name__}: {str(e)[:80]}"
            if self._failed:
                log.warning("ask_load_failed", extra={"fields": {"reason": self._failed}})
                raise AskUnavailable(self._failed)
            log.info("ask_loaded", extra={"fields": {"load_seconds": round(time.monotonic() - t0, 1),
                                                     "allow_draft": self.settings.RAG_ALLOW_DRAFT}})
            return self._qa

    # ---- όριο ανά ημέρα

    def asked_today(self, db: Session, participant: Participant, now: datetime) -> int:
        today = local_today(self.settings.tz, now)
        # Σε UTC: το SQLite συγκρίνει χωρίς ζώνη, αλλιώς 00:00–02:00 ώρα Ελλάδας το όριο δεν μετρούσε τίποτα.
        start, end = (datetime.combine(d, datetime.min.time(), tzinfo=self.settings.tz).astimezone(timezone.utc)
                      for d in (today, today + timedelta(days=1)))
        return db.scalar(select(func.count()).select_from(AuditLog).where(
            AuditLog.participant_id == participant.id, AuditLog.event == ASK_EVENT,
            AuditLog.ts >= start, AuditLog.ts < end)) or 0

    # ---- ερώτηση

    def ask(self, question: str, age_years: Optional[int] = None) -> AskResult:
        urgent = urgent_answer(question)
        # Άμεσα, χωρίς αναμονή φόρτωσης. Αν ο Βοηθός είναι ήδη φορτωμένος, το δεύτερο δίχτυ μπορεί ακόμα να ανεβάσει ένα
        # SUPPORT σε SUPPORT_SELF_HARM (γραμμή 1018)· πιο βαριά διαδρομή δεν υπάρχει.
        if urgent is not None and (self._qa is None or urgent.route == "SUPPORT_SELF_HARM"):
            return urgent
        try:
            qa = self.load()
            if not self._busy.acquire(blocking=False):
                raise AskBusy()
        except (AskUnavailable, AskBusy):
            fixed = urgent_answer(question, any_risk=True)
            if fixed is not None:
                return fixed
            raise
        try:
            return qa.answer(question, age_years)
        finally:
            self._busy.release()

    def record(self, db: Session, participant: Participant, question: str, result: AskResult) -> None:
        audit.record(db, ASK_EVENT, participant.id, question_chars=len(question), **result.audit)
        db.commit()
        log.log(logging.WARNING if result.kind == "error" else logging.INFO, "ask", extra={"fields": {
            "outcome": result.kind, "stages": result.stages, "top_similarity": result.audit.get("top_similarity"),
            "llm_failures": result.audit.get("llm_failures"), "latency_s": result.audit.get("latency_s")}})
