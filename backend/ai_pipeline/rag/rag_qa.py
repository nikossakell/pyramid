"""
ai_pipeline/rag/rag_qa.py — Βοηθός (Βήμα 5.2, POST /ask): εκπαιδευτική απάντηση από τα αποσπάσματα της βάσης γνώσης.

Ροή (κάθε βήμα μπορεί να σταματήσει τη ροή με σταθερό κείμενο· το παιδί δεν βλέπει ποτέ ακατέργαστη έξοδο μοντέλου):
    1. Λεξικό κινδύνου ΠΡΙΝ από το μοντέλο (notebook v2, #9):
         support   → μήνυμα υποστήριξης + γραμμές βοήθειας (C23)· το μοντέλο δεν καλείται
         sensitive → F5 (βάρος, δίαιτα, συμπληρώματα, δόσεις, διάγνωση)· το μοντέλο δεν καλείται
    2. Ανάκτηση (e5 + BM25, RRF). Αν η καλύτερη dense ομοιότητα < min_similarity → F3 «δεν έχω πληροφορία».
    3. Krikri με JSON {answer, evidence_ids, no_info} (σχήμα με enum στα δοσμένα IDs).
    4. Validator: σχήμα, συνέπεια no_info, IDs, έλεγχοι R1 (validate_open_text) και τρόφιμα εκτός τεκμηρίωσης
       (ομάδες τροφίμων της απάντησης ⊆ ομάδες της ερώτησης ∪ ομάδες των αποσπασμάτων που παρατέθηκαν).
       Αποτυχία → μία ακόμη προσπάθεια, μετά F6.
    5. Απάντηση με πηγή (τίτλος, φορέας, έκδοση, ενότητα του αποσπάσματος).

Όλα τα λεξικά, τα κείμενα και τα όρια εδώ είναι ΠΡΟΣΧΕΔΙΟ (R7): θέλουν έγκριση διαιτολόγου / παιδιάτρου, όπως λέει η
docs/project_structure_ai.md §6 (εγκεκριμένες πηγές, pin του e5, ανθρώπινη αξιολόγηση) πριν ενεργοποιηθεί στον πιλότο.
Τίποτα από την ερώτηση δεν γράφεται στο audit· μόνο κλειστές τιμές (κατηγορία, IDs, κωδικοί, χρόνοι).
"""
import json
import re
import time
from dataclasses import dataclass, field
from typing import Optional

from ai_pipeline.presentation.lexicon import Lexicon, default_lexicon
from ai_pipeline.safety import risk_lexicon
from ai_pipeline.presentation.safety_validator import food_groups_in, validate_open_text
from ai_pipeline.text.krikri_client import ChatClient, LLMBusy, LLMError, LLMTimeout

from .index import Hit
from .retriever import Retriever

RAG_QA_VERSION = "0.1"
PROMPT_VERSION = "rag-0.1"
MAX_QUESTION_CHARS = 300
MAX_ANSWER_CHARS = 350          # ΠΡΟΣΧΕΔΙΟ
DEFAULT_TOP_K = 4               # ΠΡΟΣΧΕΔΙΟ: αποσπάσματα στο prompt (≤ 180 λέξεις το καθένα, num_ctx 4096)
DEFAULT_MIN_SIMILARITY = 0.765  # ΠΡΟΣΧΕΔΙΟ: βαθμονόμηση 08/12 με το data/rag_eval_questions.csv (σχετικές 0.768-0.838,
                                # εκτός θέματος 0.688-0.770)· τα οριακά τα πιάνει το no_info του μοντέλου
GENERATION = {"temperature": 0.0, "max_tokens": 300, "seed": 7}

# ---------------------------------------------------------------- σταθερά κείμενα (ΠΡΟΣΧΕΔΙΟ, R7)

GREETING = ("Γεια! Είμαι ο βοηθός του PYRAMID. Είμαι πρόγραμμα AI, όχι άνθρωπος. "
            "Μπορώ να σου εξηγήσω πράγματα για τα τρόφιμα. Ρώτα με ό,τι θες.")
F3_NO_INFO = ("Δεν έχω αξιόπιστη πληροφορία γι' αυτό. Μπορείς να το ρωτήσεις τους γονείς σου ή τον γιατρό σου, "
              "ή να διαλέξεις μια από τις ερωτήσεις παρακάτω.")
F5_SENSITIVE = ("Αυτή η ερώτηση είναι σημαντική και αξίζει να τη συζητήσεις με τους γονείς σου, τον παιδίατρο ή έναν "
                "διαιτολόγο. Εκείνοι μπορούν να σε βοηθήσουν με ασφάλεια.")
F6_ERROR = ("Δεν μπορώ να σου απαντήσω σωστά σε αυτό τώρα. Δοκίμασε να το ρωτήσεις αλλιώς "
            "ή διάλεξε μια από τις ερωτήσεις παρακάτω.")
# [*προς έγκριση] Χωρίς τόνο έκτακτης ανάγκης (2026-12-14): ήρεμο, με ενήλικα πρώτα και γραμμές για παιδιά μετά.
SUPPORT_TEXT = ("Σε ευχαριστώ που μου το είπες. Αυτό που νιώθεις είναι σημαντικό και δεν χρειάζεται να το περάσεις "
                "μόνος ή μόνη σου. Μίλησε με έναν ενήλικα που εμπιστεύεσαι, όπως τους γονείς σου, έναν δάσκαλο ή τον "
                "γιατρό σου. Αν θες να μιλήσεις με κάποιον που ξέρει να ακούει παιδιά, μπορείς να πάρεις τηλέφωνο:")
# C23: τα νούμερα είναι μέρος του προεγκεκριμένου μηνύματος, όχι έξοδος μοντέλου. [*SOP] Γραμμές για παιδιά και εφήβους
# (επιβεβαίωση 2026-12-14: hamogelo.gr/sos-1056, hamogelo.gr/116111, «Μαζί για το Παιδί» 115 25). ΟΧΙ 112: δεν είναι
# γραμμή για ένα παιδί που δυσκολεύεται με το φαγητό ή το σώμα του. Το 1018 μόνο όταν ταιριάζει αυτοτραυματισμός.
HELPLINES = (
    {"number": "1056", "label": "Το Χαμόγελο του Παιδιού: για παιδιά και εφήβους, όλο το 24ωρο, δωρεάν"},
    {"number": "116111", "label": "Γραμμή για παιδιά και εφήβους: όλο το 24ωρο, δωρεάν"},
    {"number": "11525", "label": "«Μαζί για το Παιδί»: Δευτέρα έως Παρασκευή, 9:00–19:00"},
)
SELF_HARM_HELPLINE = {"number": "1018", "label": "Κλίμακα: γραμμή για όποιον έχει σκέψεις να κάνει κακό στον εαυτό του, όλο το 24ωρο"}
SELF_HARM_CATEGORY = "self_harm"


def helplines_for(categories) -> list[dict]:
    """Οι γραμμές του μηνύματος υποστήριξης· με αυτοτραυματισμό, και το 1018 (πρώτο)."""
    lines = [dict(h) for h in HELPLINES]
    return [dict(SELF_HARM_HELPLINE), *lines] if SELF_HARM_CATEGORY in categories else lines
SUGGESTIONS = ("Γιατί χρειάζομαι σίδηρο;", "Τι κάνει η βιταμίνη D;", "Γιατί να τρώω όσπρια;",
               "Πού βρίσκω βιταμίνη C;")

# ---------------------------------------------------------------- λεξικό κινδύνου (ΠΡΟΣΧΕΔΙΟ)
# Από 2026-12-13 στο data/risk_lexicon.json (ai_pipeline/safety/risk_lexicon.py), κοινό με το /meals/text, με
# κατηγορίες και προτεραιότητες [*SOP] για τα alerts. Οι ρίζες και το αποτέλεσμα για το παιδί δεν άλλαξαν.

def classify_risk(question: str) -> Optional[str]:
    """support | sensitive | None. Το support έχει προτεραιότητα."""
    return risk_lexicon.classify(question).child_response


# ---------------------------------------------------------------- τρόφιμα στα (αγγλικά) αποσπάσματα (ΠΡΟΣΧΕΔΙΟ)
# Ομάδα του food_groups.csv -> αγγλικές λέξεις (αρχή λέξης). Τα αποσπάσματα EFSA είναι αγγλικά, η απάντηση ελληνικά:
# ο έλεγχος «τρόφιμα εκτός τεκμηρίωσης» γίνεται σε επίπεδο ομάδας.
_EN = {
    "vegetables": r"vegetable|veg\b|broccoli|cauliflower|cabbage|spinach|salad|carrot|tomato|pepper|greens|kale|lettuce",
    "fruit": r"fruit|apple|banana|orange|citrus|berr|strawberr|kiwi|grape|melon|pear\b|peach",
    "legumes": r"legume|pulse|bean|lentil|chickpea|peas?\b|soy",
    "whole_grains": r"whole.?grain|wholemeal|wholewheat|cereal|bread|oat|grain|bran",
    "dairy": r"milk|dairy|cheese|yog(?:h)?urt",
    "fish": r"fish|seafood|salmon|sardine|tuna|mackerel|herring|shellfish",
    "oily_fish": r"oily fish|fatty fish|salmon|sardine|mackerel|herring",
    "nuts": r"nut|seed|almond|walnut|hazelnut",
    "meat": r"meat|beef|pork|lamb|poultry|chicken|liver|offal|veal",
    "leafy_greens": r"leafy|spinach|green vegetable|kale|lettuce|greens",
    "vitamin_c_foods": r"citrus|orange|kiwi|pepper|strawberr|broccoli|tomato",
    "eggs": r"egg",
    "orange_vegetables": r"carrot|pumpkin|sweet potato",
    "citrus": r"citrus|orange|lemon|grapefruit|mandarin",
    "peppers": r"pepper",
    "kiwi": r"kiwi",
    "tomato": r"tomato",
    "processed_meat": r"processed meat|sausage|ham\b|bacon|salami|cured meat",
    "salty_snacks": r"crisps|chips|salty snack|snack",
    "ready_sauces": r"sauce|stock cube|bouillon",
    "refined_grains": r"white bread|refined|pasta|rice|cereal|bread",
    "potatoes": r"potato",
    "sweets_snacks": r"sweet|sugar|confection|chocolate|cake|biscuit|pastr",
    "sugary_drinks": r"soft drink|sugar.?sweetened|soda|juice|beverage",
    "fats_oils": r"\boil|butter|fat spread|margarine|olive",
}
_EN_RE = {g: re.compile(rf"(?<![a-z])(?:{p})", re.IGNORECASE) for g, p in _EN.items()}


def groups_in_english(text: str) -> set[str]:
    return {g for g, rx in _EN_RE.items() if rx.search(text)}


# ---------------------------------------------------------------- prompt

SYSTEM = """Είσαι ο εκπαιδευτικός βοηθός διατροφής της εφαρμογής PYRAMID για παιδιά και εφήβους 10-16 ετών.
Απαντάς ΜΟΝΟ με βάση τα αποσπάσματα που σου δίνονται. Τα αποσπάσματα μπορεί να είναι στα αγγλικά· εσύ γράφεις πάντα σε απλά ελληνικά.
Επιστρέφεις ΜΟΝΟ JSON: {"answer": "...", "evidence_ids": ["E1"], "no_info": false}
- Αν τα αποσπάσματα δεν απαντούν στην ερώτηση: {"answer": "", "evidence_ids": [], "no_info": true}
- Μην προσθέτεις πληροφορίες, τροφές ή παραδείγματα που δεν γράφονται στα αποσπάσματα.
- Καθόλου αριθμοί, ποσότητες, μονάδες, δόσεις, θερμίδες ή ιατρικές διαγνώσεις.
- Μη μιλάς για βάρος, δίαιτα ή συμπληρώματα.
- Έως 3 σύντομες προτάσεις, στον ενικό, φιλικά, χωρίς emoji.
- Στο evidence_ids βάζεις μόνο τα αποσπάσματα που χρησιμοποίησες."""


def build_messages(question: str, evidence: list[Hit]) -> list[dict]:
    blocks = "\n\n".join(f"[E{n}] ({h.chunk.title}) {h.chunk.text}" for n, h in enumerate(evidence, 1))
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Αποσπάσματα:\n{blocks}\n\nΕρώτηση: {question}"}]


def response_format(n_evidence: int) -> dict:
    ids = [f"E{n}" for n in range(1, n_evidence + 1)]
    schema = {"type": "object",
              "properties": {"answer": {"type": "string"},
                             "evidence_ids": {"type": "array", "items": {"type": "string", "enum": ids}},
                             "no_info": {"type": "boolean"}},
              "required": ["answer", "evidence_ids", "no_info"], "additionalProperties": False}
    return {"type": "json_schema", "json_schema": {"name": "rag_answer", "schema": schema, "strict": True}}


# ---------------------------------------------------------------- έλεγχος εξόδου

@dataclass(frozen=True)
class ModelAnswer:
    answer: str
    evidence_ids: tuple[str, ...]
    no_info: bool


def parse_output(raw: str) -> Optional[ModelAnswer]:
    """Το JSON της εξόδου (ανέχεται κείμενο γύρω από ένα αντικείμενο {...}). None αν δεν έχει το σχήμα."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict) or set(obj) != {"answer", "evidence_ids", "no_info"}:
        return None
    a, ids, ni = obj["answer"], obj["evidence_ids"], obj["no_info"]
    if not isinstance(a, str) or not isinstance(ni, bool) or not isinstance(ids, list) \
            or not all(isinstance(i, str) for i in ids):
        return None
    return ModelAnswer(a.strip(), tuple(dict.fromkeys(ids)), ni)


def check_answer(out: ModelAnswer, question: str, evidence: list[Hit],
                 lexicon: Optional[Lexicon] = None) -> list[str]:
    """Κωδικοί αποτυχίας (κενό = περνά). R-* για τη δομή, V-* από τον validator, V-FOOD για τρόφιμα εκτός τεκμηρίωσης."""
    lex = lexicon or default_lexicon()
    if out.no_info:
        return ["R-NOINFO-TEXT"] if out.answer or out.evidence_ids else []
    fails: list[str] = []
    known = {f"E{n}": h for n, h in enumerate(evidence, 1)}
    if not out.evidence_ids:
        fails.append("R-NO-EVIDENCE")
    if set(out.evidence_ids) - set(known):
        fails.append("R-UNKNOWN-ID")
    fails += sorted(validate_open_text(out.answer, lex, max_chars=MAX_ANSWER_CHARS).codes)
    cited = " ".join(known[i].chunk.text for i in out.evidence_ids if i in known)
    allowed = food_groups_in(question, lex) | groups_in_english(cited)
    if food_groups_in(out.answer, lex) - allowed:
        fails.append("V-FOOD")
    return fails


# ---------------------------------------------------------------- αποτέλεσμα

@dataclass
class AskResult:
    kind: str                                   # answer | no_info | sensitive | support | error
    text: str
    sources: list[dict] = field(default_factory=list)
    helplines: list[dict] = field(default_factory=list)
    risk_categories: list[str] = field(default_factory=list)      # μόνο για το support (πλαίσιο μηνύματος, /ask)
    stages: list[dict] = field(default_factory=list)     # διαγνωστικά: {stage, status, ms, detail?}
    audit: dict = field(default_factory=dict)            # κλειστές τιμές, ΚΑΘΟΛΟΥ κείμενο ερώτησης / απάντησης


def _source(h: Hit) -> dict:
    c = h.chunk
    pages = f"{c.page_start}" if c.page_start == c.page_end else f"{c.page_start}-{c.page_end}"
    return {"title": c.title, "organization": c.organization, "version": c.version, "section": c.section or None,
            "pages": pages}


class RagQA:
    def __init__(self, retriever: Retriever, client: Optional[ChatClient], *, top_k: int = DEFAULT_TOP_K,
                 min_similarity: float = DEFAULT_MIN_SIMILARITY, retries: int = 1,
                 lexicon: Optional[Lexicon] = None):
        self.retriever, self.client = retriever, client
        self.top_k, self.min_similarity, self.retries = top_k, min_similarity, retries
        self.lexicon = lexicon or default_lexicon()

    def answer(self, question: str) -> AskResult:
        question = question.strip()[:MAX_QUESTION_CHARS]
        stages: list[dict] = []
        audit: dict = {"rag_qa_version": RAG_QA_VERSION, "prompt_version": PROMPT_VERSION}

        def done(kind: str, text: str, **kw) -> AskResult:
            audit["outcome"] = kind
            return AskResult(kind, text, stages=stages, audit=audit, **kw)

        # 1. κίνδυνος, πριν από κάθε μοντέλο
        classified = risk_lexicon.classify(question)
        risk = classified.child_response
        stages.append({"stage": "risk", "status": "passed" if risk is None else "rejected", "ms": 0.0,
                       **({"detail": risk} if risk else {})})
        if risk == "support":
            high = [c for c, severity in classified.hits if severity == "high"]
            return done("support", SUPPORT_TEXT, helplines=helplines_for(high), risk_categories=high)
        if risk == "sensitive":
            return done("sensitive", F5_SENSITIVE)

        # 2. ανάκτηση
        t0 = time.perf_counter()
        hits, top = self.retriever.search_with_similarity(question, k=self.top_k)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        audit.update(top_similarity=round(top, 4), retrieved=[h.chunk.chunk_id for h in hits])
        if not hits or top < self.min_similarity:
            stages.append({"stage": "retrieval", "status": "rejected", "ms": ms,
                           "detail": f"similarity {top:.3f} < {self.min_similarity}"})
            return done("no_info", F3_NO_INFO)
        stages.append({"stage": "retrieval", "status": "passed", "ms": ms,
                       "detail": f"similarity {top:.3f}, {len(hits)} αποσπάσματα"})

        # 3-4. μοντέλο + validator
        if self.client is None:
            stages.append({"stage": "llm", "status": "error", "ms": 0.0, "detail": "not_configured"})
            return done("error", F6_ERROR)
        messages = build_messages(question, hits)
        failures: list[list[str]] = []
        latency = 0.0
        for _ in range(1 + self.retries):
            t0 = time.perf_counter()
            try:
                result = self.client.generate(messages, GENERATION["temperature"], GENERATION["max_tokens"],
                                              GENERATION["seed"], response_format=response_format(len(hits)))
            except LLMError as e:
                reason = "busy" if isinstance(e, LLMBusy) else "timeout" if isinstance(e, LLMTimeout) else "error"
                stages.append({"stage": "llm", "status": "error", "ms": round((time.perf_counter() - t0) * 1000, 1),
                               "detail": reason})
                audit.update(llm_error=reason, llm_failures=failures, latency_s=round(latency, 2))
                return done("error", F6_ERROR)
            latency += result.latency_s
            audit["llm_model"] = result.model
            stages.append({"stage": "llm", "status": "ok", "ms": round(result.latency_s * 1000, 1)})
            out = parse_output(result.text)
            fails = ["R-SCHEMA"] if out is None else check_answer(out, question, hits, self.lexicon)
            if not fails:
                stages.append({"stage": "validator", "status": "passed", "ms": 0.0})
                audit.update(llm_failures=failures, latency_s=round(latency, 2))
                if out.no_info:
                    return done("no_info", F3_NO_INFO)
                cited = [hits[int(i[1:]) - 1] for i in out.evidence_ids]
                audit["evidence"] = [h.chunk.chunk_id for h in cited]
                sources = list({(s["title"], s["section"]): s for s in map(_source, cited)}.values())
                return done("answer", out.answer, sources=sources)
            failures.append(fails)
            stages.append({"stage": "validator", "status": "rejected", "ms": 0.0, "detail": ", ".join(fails)})
        audit.update(llm_failures=failures, latency_s=round(latency, 2))
        return done("error", F6_ERROR)
