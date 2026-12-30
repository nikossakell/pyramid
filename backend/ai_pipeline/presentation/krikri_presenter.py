"""
ai_pipeline/presentation/krikri_presenter.py — Βήμα 4.1: φιλική διατύπωση με Krikri, πάντα με δίχτυ ασφαλείας.

Για κάθε απόφαση που φτάνει στο παιδί (EngineResult.feedback):

    ασφάλεια ενεργή (safety.suppress)? ──► τίποτα (το Krikri ΔΕΝ καλείται)
    σταθερό κείμενο (templates.py) ──► validator ──► αποτυχία ──► τίποτα (το Krikri ΔΕΝ καλείται)
    Krikri (αν υπάρχει client) ──► καθαρισμός ──► validator ──► OK ──► κείμενο Krikri
                                                              └─► αποτυχία / σφάλμα / timeout ──► σταθερό κείμενο

Κανόνας 1: το Krikri δεν αποφασίζει τίποτα· κανόνας 2: δεν βλέπει και δεν γράφει αριθμούς·
κανόνας 4: validator μετά από κάθε έξοδο· κανόνας 5: audit με hashes prompt και εξόδου.
Ο presenter δεν γράφει σε βάση: επιστρέφει PresentedMessage με audit(), όπως το engine.

mode="approved" (0.3, προεπιλογή της εφαρμογής): το Krikri δεν καλείται. Εμφανίζεται το κείμενο Krikri που ενέκρινε ο
γιατρός για αυτό ακριβώς το σταθερό κείμενο (approved.py), αλλιώς το σταθερό. mode="live": όπως παρακάτω.

Δύο βήματα (0.2, docs/decisions/2026-12-01_krikri_presenter_async.txt):
    prepare()   άμεσο, ΔΕΝ καλεί ποτέ το LLM: το σταθερό κείμενο και το message_key
    present()   prepare() και μετά κλήση του LLM (μπορεί να αργήσει). Η εφαρμογή το τρέχει ΜΟΝΟ στο παρασκήνιο (jobs).
"""
import hashlib
import json
import logging
import re
import threading
from collections import deque
from dataclasses import dataclass, field, replace
from typing import Callable, Hashable, Optional

from rule_engine.models import RuleDecision
from rule_engine.safety_rules import SafetyDecision

from ai_pipeline.text.krikri_client import ChatClient, LLMBusy, LLMError, LLMTimeout

from .approved import approval_hash, default_approved
from .lexicon import Lexicon, default_lexicon
from .prompts import PROMPT_VERSION, build_messages, prompt_hash
from .safety_validator import VALIDATOR_VERSION, validate_child_text
from .templates import TEMPLATES_VERSION, TemplateError, render_fallback

PRESENTER_VERSION = "0.3"
DEFAULT_PARAMS = {"temperature": 0.3, "max_tokens": 150, "seed": 42}   # 0,3 όπως το final_plan· seed για επανάληψη

_log = logging.getLogger("pyramid.presenter")
_LABEL = re.compile(r"^\s*(νέα διατύπωση|διατύπωση|μήνυμα|απάντηση)\s*:\s*", re.IGNORECASE)
_QUOTES = "\"'«»“”„‘’"


def clean_output(text: str) -> str:
    """Μόνο μορφή, ποτέ περιεχόμενο: κενά, εισαγωγικά, ετικέτα «Μήνυμα:», markdown έντονα.
    Ο validator κρίνει το καθαρισμένο κείμενο, δηλαδή ακριβώς αυτό που θα δει το παιδί."""
    t = " ".join(text.split())
    t = _LABEL.sub("", t)
    t = t.replace("**", "").replace("__", "")
    t = t.strip().strip(_QUOTES).strip()
    return t


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PresentedMessage:
    decision: RuleDecision
    text: Optional[str]                       # None = τίποτα στο παιδί
    source: str                               # "llm" | "approved" | "template" | "none"
    template_id: Optional[str] = None
    # γιατί όχι llm: pending | busy | timeout | error | validator | no_client | safety | no_template | template_invalid
    # | not_approved (mode="approved")
    reason: Optional[str] = None
    message_key: Optional[str] = None         # «το ίδιο μήνυμα»: βλ. KrikriPresenter._message_key (None χωρίς client)
    llm_model: Optional[str] = None
    llm_prompt_hash: Optional[str] = None
    llm_output_hashes: tuple[str, ...] = ()
    llm_failures: tuple[tuple[str, ...], ...] = ()   # κωδικοί validator ανά απορριφθείσα προσπάθεια
    llm_error: Optional[str] = None
    latency_s: float = 0.0
    lexicon_versions: dict = field(default_factory=dict)

    def audit(self) -> dict:
        """Κανόνας 5. Χωρίς ταυτότητα παιδιού (την προσθέτει το service layer), χωρίς research_values."""
        d = self.decision
        return {
            "rule_id": d.rule_id, "rule_version": d.rule_version, "message_template_id": d.message_template_id,
            "template_used": self.template_id, "source": self.source, "reason": self.reason,
            "message_key": self.message_key,
            "shown_text": self.text, "shown_text_sha256": _sha(self.text) if self.text else None,
            "safety_validator_passed": self.source in ("llm", "approved", "template"),
            "llm_model": self.llm_model, "llm_prompt_hash": self.llm_prompt_hash,
            "llm_output_hashes": list(self.llm_output_hashes),
            "llm_failures": [list(f) for f in self.llm_failures], "llm_error": self.llm_error,
            "latency_s": round(self.latency_s, 3), "citation": d.citation,
            "presenter_version": PRESENTER_VERSION, "prompt_version": PROMPT_VERSION,
            "validator_version": VALIDATOR_VERSION, "templates_version": TEMPLATES_VERSION, "lexicon_versions": dict(self.lexicon_versions),
        }


class BackgroundJobs:
    """Δουλειές στο παρασκήνιο, μόνο στη μνήμη: ΕΝΑ daemon thread, με τη σειρά που μπήκαν, το πολύ μία ανά κλειδί.
    Το thread ξεκινά όταν υπάρχει δουλειά και τελειώνει όταν αδειάσει η ουρά. Με επανεκκίνηση της διεργασίας όλα
    χάνονται· ο καλών τα ξαναζητά. Δύο βήματα, ώστε η δουλειά να ξεκινά μετά το commit του καλούντα:
    reserve(key), και μετά start(key, job) ή release(key)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._keys: set[Hashable] = set()         # δεσμευμένα, στην ουρά ή σε εκτέλεση
        self._queue: deque[tuple[Hashable, Callable[[], None]]] = deque()
        self._running = False

    def pending_count(self) -> int:
        with self._lock:
            return len(self._keys)

    def is_pending(self, key: Hashable) -> bool:
        with self._lock:
            return key in self._keys

    def reserve(self, key: Hashable, max_pending: int) -> str:
        """reserved: ο καλών ΠΡΕΠΕΙ να καλέσει start ή release· pending: υπάρχει ήδη· busy: γεμάτη ουρά."""
        with self._lock:
            if key in self._keys:
                return "pending"
            if len(self._keys) >= max_pending:
                return "busy"
            self._keys.add(key)
            return "reserved"

    def release(self, key: Hashable) -> None:
        with self._lock:
            self._keys.discard(key)

    def start(self, key: Hashable, job: Callable[[], None]) -> None:
        """Δεν πετά εξαίρεση: αν δεν ξεκινά thread, η δουλειά χάνεται (όπως σε επανεκκίνηση)."""
        with self._lock:
            self._queue.append((key, job))
            if self._running:
                return
            try:
                threading.Thread(target=self._work, name="presenter-jobs", daemon=True).start()
                self._running = True
            except Exception as e:
                self._queue.clear()               # χωρίς ενεργό thread, η ουρά είχε μόνο αυτή τη δουλειά
                self._keys.discard(key)
                _log.warning("presenter_job_not_started", extra={"fields": {"error": type(e).__name__}})

    def _work(self) -> None:
        while True:
            with self._lock:
                if not self._queue:
                    self._running = False
                    return
                key, job = self._queue.popleft()
            try:
                job()
            except BaseException as e:            # ούτε SystemExit δεν σταματά την ουρά. Μόνο ο τύπος στο log: το
                # μήνυμα μπορεί να έχει κείμενο ή παραμέτρους SQL
                _log.warning("presenter_job_failed", extra={"fields": {"error": type(e).__name__}})
            finally:
                self.release(key)


class KrikriPresenter:
    def __init__(self, client: Optional[ChatClient] = None, lexicon: Optional[Lexicon] = None,
                 params: Optional[dict] = None, retries: int = 0, mode: str = "live",
                 approved: Optional[dict[str, str]] = None):
        """client=None: μόνο σταθερά κείμενα (η εφαρμογή λειτουργεί και χωρίς LLM).
        retries: επιπλέον προσπάθειες αν ο validator απορρίψει (κάθε προσπάθεια κοστίζει χρόνο GPU)."""
        if mode not in ("approved", "live"):
            raise ValueError(f"unknown presenter mode {mode!r}")
        self.mode = mode
        self.approved = (default_approved() if approved is None else approved) if mode == "approved" else {}
        self.client = client if mode == "live" else None
        self.lexicon = lexicon or default_lexicon()
        self.params = dict(DEFAULT_PARAMS, **(params or {}))
        self.retries = retries
        self.jobs = BackgroundJobs()

    def _message_key(self, decision: RuleDecision, p_hash: str) -> str:
        """Πότε δύο μηνύματα είναι «το ίδιο»: ίδιο prompt, παράμετροι και μοντέλο (p_hash) ΚΑΙ ίδιος έλεγχος (κανόνας,
        επιτρεπόμενες ομάδες, validator, λεξικά). Αν αλλάξει κάτι, παλιό κείμενο Krikri δεν χρησιμοποιείται."""
        blob = json.dumps([p_hash, decision.rule_id, decision.rule_version, list(decision.food_group_hint),
                           decision.status.value, PRESENTER_VERSION, PROMPT_VERSION, VALIDATOR_VERSION, TEMPLATES_VERSION,
                           self.lexicon.versions], sort_keys=True)
        return _sha(blob)

    def prepare(self, decision: RuleDecision, safety: Optional[SafetyDecision] = None,
                age_years: Optional[int] = None) -> PresentedMessage:
        """Ό,τι μπορεί να εμφανιστεί ΑΜΕΣΩΣ. Δεν καλεί ποτέ το LLM. reason="pending": μπορεί να γίνει παραγωγή."""
        return self._prepare(decision, safety, age_years)[0]

    def _prepare(self, decision: RuleDecision, safety: Optional[SafetyDecision],
                 age_years: Optional[int]) -> tuple[PresentedMessage, list[dict]]:
        lex_v = self.lexicon.versions
        if safety is not None and safety.suppress:
            return PresentedMessage(decision, None, "none", reason="safety", lexicon_versions=lex_v), []
        try:
            tid, fallback = render_fallback(decision, self.lexicon)
        except TemplateError:
            return PresentedMessage(decision, None, "none", reason="no_template", lexicon_versions=lex_v), []
        if not validate_child_text(fallback, decision, self.lexicon, safety).passed:
            return PresentedMessage(decision, None, "none", template_id=tid, reason="template_invalid",
                                    lexicon_versions=lex_v), []
        if self.mode == "approved":
            text = self.approved.get(approval_hash(decision, fallback, age_years))
            if text and validate_child_text(text, decision, self.lexicon, safety).passed:   # και το εγκεκριμένο ελέγχεται
                return PresentedMessage(decision, text, "approved", template_id=tid, lexicon_versions=lex_v), []
            return PresentedMessage(decision, fallback, "template", template_id=tid, reason="not_approved",
                                    lexicon_versions=lex_v), []
        if self.client is None:
            return PresentedMessage(decision, fallback, "template", template_id=tid, reason="no_client",
                                    lexicon_versions=lex_v), []
        messages = build_messages(decision, fallback, self.lexicon, age_years)
        p_hash = prompt_hash(messages, {**self.params, "model": self.client.model_id})
        return PresentedMessage(decision, fallback, "template", template_id=tid, reason="pending",
                                message_key=self._message_key(decision, p_hash), llm_model=self.client.model_id,
                                llm_prompt_hash=p_hash, lexicon_versions=lex_v), messages

    def present(self, decision: RuleDecision, safety: Optional[SafetyDecision] = None,
                age_years: Optional[int] = None) -> PresentedMessage:
        """prepare() και μετά κλήση του LLM: μπορεί να αργήσει όσο το όριο του client."""
        ready, messages = self._prepare(decision, safety, age_years)
        if ready.reason != "pending":
            return ready
        outputs, failures, latency, error, reason = [], [], 0.0, None, "validator"
        for _ in range(1 + self.retries):
            try:
                result = self.client.generate(messages, self.params["temperature"], self.params["max_tokens"],
                                              self.params.get("seed"))
            except LLMError as e:
                error = str(e)
                reason = "busy" if isinstance(e, LLMBusy) else "timeout" if isinstance(e, LLMTimeout) else "error"
                break
            except Exception as e:                   # π.χ. ValueError για κενό system: σταθερό κείμενο, ποτέ 500
                error, reason = f"unexpected error: {type(e).__name__}", "error"
                break
            latency += result.latency_s
            text = clean_output(result.text)
            outputs.append(_sha(text))
            check = validate_child_text(text, decision, self.lexicon, safety)
            if check.passed:
                return replace(ready, text=text, source="llm", reason=None, llm_model=result.model,
                               llm_output_hashes=tuple(outputs), llm_failures=tuple(failures), latency_s=latency)
            failures.append(tuple(sorted(check.codes)))
        return replace(ready, reason=reason, llm_output_hashes=tuple(outputs), llm_failures=tuple(failures),
                       llm_error=error, latency_s=latency)

    def prepare_all(self, engine_result) -> list[PresentedMessage]:
        """Όπως το present_all, αλλά άμεσο (prepare): ΔΕΝ καλεί το LLM."""
        age = engine_result.assessment.profile.age_years
        return [self.prepare(d, engine_result.safety, age) for d in engine_result.feedback]

    def present_all(self, engine_result) -> list[PresentedMessage]:
        """Όλη η ανατροφοδότηση μιας αξιολόγησης (EngineResult). Η ηλικία από το προφίλ, ως εύρος."""
        age = engine_result.assessment.profile.age_years
        return [self.present(d, engine_result.safety, age) for d in engine_result.feedback]
