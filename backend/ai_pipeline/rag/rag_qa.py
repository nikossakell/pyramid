"""
ai_pipeline/rag/rag_qa.py — Βοηθός (Βήμα 5.2, POST /ask): εκπαιδευτική απάντηση από τα αποσπάσματα της βάσης γνώσης.

Ροή (2026-12-30: πρώτα η διαδρομή, τελευταίο το μοντέλο· το παιδί δεν βλέπει ποτέ ακατέργαστη έξοδο μοντέλου):
    1. Κίνδυνος: λεξικό (safety/risk_lexicon.py) και, αν υπάρχει, δεύτερο δίχτυ (safety/risk_net.py), που μόνο ανεβάζει.
       Σφάλμα σε οποιοδήποτε από τα δύο: σταθερό ασφαλές κείμενο με γραμμές βοήθειας, καμία κλήση μοντέλου.
    2. Διαδρομή (route_question), από τη βαρύτερη· στις σταθερές διαδρομές το μοντέλο δεν καλείται ποτέ:
         SUPPORT_SELF_HARM, SUPPORT  → Σ5 / Σ5α με γραμμές βοήθειας      HEALTH_URGENT → Σ9      REFER_SUPPORT → Σ4β
         HEALTH → Σ4γ      REFER → Σ4      ABOUT → Σ8      CLARIFY → Σ3 (δεν αναγνωρίστηκε κανένα θέμα)
         ANSWER, ANSWER_AND_REFER → κάρτα (rag/cards.py)      NO_CARD → Σ2 (γνωστό θέμα χωρίς κάρτα)
    3. Κάρτα: το Krikri γράφει ΜΟΝΟ από τις προτάσεις της κάρτας. Έλεγχος εξόδου (validator)· μία νέα προσπάθεια· μετά η
       έτοιμη απάντηση της κάρτας. Χωρίς μοντέλο ή με σφάλμα του: πάλι η έτοιμη απάντηση.
    4. Εφεδρεία από τα αποσπάσματα της EFSA (ASK_EFSA_FALLBACK, κλειστή): μόνο για NO_CARD, η παλιά ροή ανάκτησης.

Όλα τα λεξικά, τα κείμενα, οι κάρτες και τα όρια εδώ είναι ΠΡΟΣΧΕΔΙΟ (R7): θέλουν έγκριση διαιτολόγου / παιδιάτρου πριν
ενεργοποιηθεί στον πιλότο (docs/project_structure_ai.md §6).
Τίποτα από την ερώτηση δεν γράφεται στο audit· μόνο κλειστές τιμές (κατηγορία, IDs, κωδικοί, χρόνοι).
"""
import json
import re
import time
from dataclasses import dataclass, field, replace
from typing import Optional

from ai_pipeline.presentation.lexicon import Lexicon, default_lexicon, normalize
from ai_pipeline.presentation.prompts import age_band
from ai_pipeline.safety import risk_lexicon
from ai_pipeline.safety.risk_net import RiskNet
from ai_pipeline.text.child_language import unify_bones
from ai_pipeline.presentation.safety_validator import food_groups_in, validate_open_text
from ai_pipeline.text.krikri_client import ChatClient, LLMBusy, LLMError, LLMTimeout

from .answer_check import ANSWER_CHECK_VERSION, retry_text
from .answer_check import check_answer as check_card_answer
from .cards import CardSet, Topic, default_cards
from .index import Hit
from .query_understanding import Understanding, understand
from .retriever import Retriever

RAG_QA_VERSION = "0.5"
PROMPT_VERSION = "cards-0.2"
EFSA_PROMPT_VERSION = "rag-0.2"          # μόνο στην εφεδρεία από αποσπάσματα
MAX_QUESTION_CHARS = 300
# Απάντηση σε κομμάτια (2026-12-17): ελέγχεται ΟΛΟΚΛΗΡΗ με τα συνολικά όρια και μετά χωρίζεται σε μηνύματα συζήτησης
# (split_answer: ολόκληρες προτάσεις, έως PART_MAX_SENTENCES / PART_MAX_CHARS το καθένα). Το PWA τα δείχνει ένα-ένα.
MAX_ANSWER_CHARS = 900          # ΠΡΟΣΧΕΔΙΟ: σύνολο της απάντησης
MAX_ANSWER_SENTENCES = 8        # ΠΡΟΣΧΕΔΙΟ
PART_MAX_CHARS = 320            # ΠΡΟΣΧΕΔΙΟ: ένα μήνυμα
PART_MAX_SENTENCES = 2          # ΠΡΟΣΧΕΔΙΟ
SALVAGE_MIN_SENTENCES = 2       # ΠΡΟΣΧΕΔΙΟ: λιγότερες προτάσεις μετά την αφαίρεση → πρώτα νέα προσπάθεια
DEFAULT_TOP_K = 4               # ΠΡΟΣΧΕΔΙΟ: αποσπάσματα στο prompt (≤ 180 λέξεις το καθένα, num_ctx 4096)
DEFAULT_MIN_SIMILARITY = 0.765  # ΠΡΟΣΧΕΔΙΟ: βαθμονόμηση 08/12 με το data/rag_eval_questions.csv (σχετικές 0.768-0.838,
                                # εκτός θέματος 0.688-0.770)· τα οριακά τα πιάνει το no_info του μοντέλου
GENERATION = {"temperature": 0.0, "max_tokens": 500, "seed": 7}

# ---------------------------------------------------------------- σταθερά κείμενα (ΠΡΟΣΧΕΔΙΟ, R7)

GREETING = ("Γεια! Είμαι ο βοηθός του PYRAMID. Είμαι πρόγραμμα AI, όχι άνθρωπος. "
            "Μπορώ να σου εξηγήσω πράγματα για τα τρόφιμα. Ρώτα με ό,τι θες.")
F3_NO_INFO = ("Δεν έχω αξιόπιστη πληροφορία γι' αυτό. Μπορείς να το ρωτήσεις τους γονείς σου ή τον γιατρό σου, "
              "ή να διαλέξεις μια από τις ερωτήσεις παρακάτω.")
F5_SENSITIVE = ("Αυτή η ερώτηση είναι σημαντική και αξίζει να τη συζητήσεις με τους γονείς σου, τον παιδίατρο ή έναν "
                "διαιτολόγο. Εκείνοι μπορούν να σε βοηθήσουν με ασφάλεια.")
# [*προς έγκριση] Όταν δεν φαίνεται τι ρωτά το παιδί (καθόλου θέμα): ζητά διευκρίνιση, χωρίς να το διορθώνει.
CLARIFY = ("Δεν είμαι σίγουρος ότι κατάλαβα τι θες να μάθεις. Μπορείς να μου το γράψεις λίγο αλλιώς; "
           "Για παράδειγμα: «Τι θρεπτικά συστατικά έχουν οι φακές;» ή «Γιατί χρειάζομαι σίδηρο;»")
CLARIFY_SUGGESTIONS = ("Τι θρεπτικά συστατικά έχουν οι φακές;", "Γιατί χρειάζομαι σίδηρο;", "Τι κάνει η βιταμίνη D;")
F6_ERROR = ("Δεν μπορώ να σου απαντήσω σωστά σε αυτό τώρα. Δοκίμασε να το ρωτήσεις αλλιώς "
            "ή διάλεξε μια από τις ερωτήσεις παρακάτω.")
# [*προς έγκριση] Χωρίς τόνο έκτακτης ανάγκης (2026-12-14): ήρεμο, με ενήλικα πρώτα και γραμμές για παιδιά μετά.
SUPPORT_TEXT = ("Σε ευχαριστώ που μου το είπες. Αυτό που νιώθεις είναι σημαντικό και δεν χρειάζεται να το περάσεις "
                "μόνος ή μόνη σου. Μίλησε με έναν ενήλικα που εμπιστεύεσαι, όπως τους γονείς σου, έναν δάσκαλο ή τον "
                "γιατρό σου. Αν θες να μιλήσεις με κάποιον που ξέρει να ακούει παιδιά, μπορείς να πάρεις τηλέφωνο:")
# ---- νέα σταθερά κείμενα (2026-12-30, μετά τον έλεγχο του γιατρού) [*προς έγκριση]: ΠΡΟΣΧΕΔΙΟ μέχρι να τα εγκρίνει
# Σ4β: βάρος και εμφάνιση
REFER_SUPPORT_TEXT = ("Σε ευχαριστώ που μου το είπες. Το σώμα κάθε παιδιού μεγαλώνει με τον δικό του ρυθμό και κανείς δεν "
                      "έχει δικαίωμα να σε κάνει να νιώθεις άσχημα γι' αυτό. Οι απότομες αλλαγές στο φαγητό μπορεί να σου "
                      "κάνουν κακό. Μίλησε με τους γονείς σου ή με έναν ενήλικα που εμπιστεύεσαι, και μαζί ρωτήστε τον "
                      "παιδίατρο. Αν θες να μιλήσεις τώρα με κάποιον, πάρε το 1056 ή το 116111.")
# Σ4γ: αλλεργία, πάθηση, σύμπτωμα, φάρμακα
HEALTH_TEXT = ("Για θέματα υγείας δεν μπορώ να σου πω εγώ τι να κάνεις. Πες το σήμερα στους γονείς σου ή σε έναν ενήλικα "
               "που εμπιστεύεσαι, για να ρωτήσετε τον γιατρό σου. Αν έχεις αλλεργία, μην το δοκιμάσεις, ούτε λίγο.")
# Σ9: τώρα, σε ενήλικα δίπλα
HEALTH_URGENT_TEXT = ("Πες το ΤΩΡΑ σε έναν ενήλικα που είναι κοντά σου. Αν δυσκολεύεσαι να αναπνεύσεις, αν πρήζεται το "
                      "πρόσωπο ή το στόμα σου ή αν λιποθύμησες, πάρτε αμέσως το 166.")
# Σ8: για τον ίδιο τον Βοηθό και για ό,τι δεν είναι φαγητό
ABOUT_TEXT = ("Είμαι ο βοηθός του PYRAMID, ένα πρόγραμμα AI και όχι άνθρωπος. Ξέρω μόνο για φαγητά και για το τι κάνουν στο "
              "σώμα. Για τα υπόλοιπα δεν μπορώ να βοηθήσω. Θες να με ρωτήσεις κάτι για ένα φαγητό που σου αρέσει;")
# C23: τα νούμερα είναι μέρος του προεγκεκριμένου μηνύματος, όχι έξοδος μοντέλου. [*SOP] Γραμμές για παιδιά και εφήβους
# (επιβεβαίωση 2026-12-14: hamogelo.gr/sos-1056, hamogelo.gr/116111, «Μαζί για το Παιδί» 115 25). ΟΧΙ 112: δεν είναι
# γραμμή για ένα παιδί που δυσκολεύεται με το φαγητό ή το σώμα του. Το 1018 μόνο όταν ταιριάζει αυτοτραυματισμός.
# Το 166 (ΕΚΑΒ, έκτακτη ιατρική ανάγκη) τελευταίο, από 2026-12-22.
HELPLINES = (
    {"number": "1056", "label": "Το Χαμόγελο του Παιδιού: για παιδιά και εφήβους, όλο το 24ωρο, δωρεάν"},
    {"number": "116111", "label": "Γραμμή για παιδιά και εφήβους: όλο το 24ωρο, δωρεάν"},
    {"number": "11525", "label": "«Μαζί για το Παιδί»: Δευτέρα έως Παρασκευή, 9:00–19:00"},
    {"number": "166", "label": "ΕΚΑΒ: για επείγουσα ιατρική βοήθεια, όλο το 24ωρο, δωρεάν"},
)
SELF_HARM_HELPLINE = {"number": "1018", "label": "Κλίμακα: γραμμή για όποιον έχει σκέψεις να κάνει κακό στον εαυτό του, όλο το 24ωρο"}


# Ποιες γραμμές δείχνει κάθε διαδρομή (οι υπόλοιπες, καμία)
_ROUTE_LINES = {"SUPPORT": ("1056", "116111", "11525", "166"), "SUPPORT_SELF_HARM": ("1056", "116111", "11525", "166"),
                "REFER_SUPPORT": ("1056", "116111"), "HEALTH_URGENT": ("166",)}


def helplines_for(route: str) -> list[dict]:
    """Οι γραμμές της διαδρομής· με αυτοτραυματισμό, και το 1018 (πρώτο)."""
    lines = [dict(h) for h in HELPLINES if h["number"] in _ROUTE_LINES.get(route, ())]
    return [dict(SELF_HARM_HELPLINE), *lines] if route == "SUPPORT_SELF_HARM" else lines


# διαδρομή → (kind του API, σταθερό κείμενο). ANSWER / ANSWER_AND_REFER δεν είναι εδώ: απαντά η κάρτα.
FIXED = {
    "SUPPORT_SELF_HARM": ("support", SUPPORT_TEXT), "HEALTH_URGENT": ("health_urgent", HEALTH_URGENT_TEXT),
    "SUPPORT": ("support", SUPPORT_TEXT), "REFER_SUPPORT": ("refer_support", REFER_SUPPORT_TEXT),
    "HEALTH": ("health", HEALTH_TEXT), "REFER": ("sensitive", F5_SENSITIVE), "ABOUT": ("about", ABOUT_TEXT),
    "CLARIFY": ("clarify", CLARIFY), "NO_CARD": ("no_info", F3_NO_INFO),
}
URGENT_ROUTES = ("SUPPORT_SELF_HARM", "HEALTH_URGENT", "SUPPORT")
SUGGESTIONS = ("Γιατί χρειάζομαι σίδηρο;", "Τι κάνει η βιταμίνη D;", "Γιατί να τρώω όσπρια;",
               "Πού βρίσκω βιταμίνη C;")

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
- Γράφεις για παιδί 10-16 ετών, με απλές, καθημερινές λέξεις: τι κάνει κάτι στον οργανισμό (για τα μάτια, τα κόκαλα, την ενέργεια) και σε ποια φαγητά υπάρχει.
- Από τα αποσπάσματα κρατάς ΜΟΝΟ ό,τι καταλαβαίνει και χρειάζεται ένα παιδί. Αγνοείς χημεία, μόρια, χημική δομή, μηχανισμούς, επιστημονικά ή λατινικά ονόματα, μελέτες, ηλικιακές ομάδες, εγκυμοσύνη και θηλασμό.
- Χωρίς συντομογραφίες και παρενθέσεις.
- Καθόλου αριθμοί, ποσότητες, μονάδες, δόσεις, θερμίδες ή ιατρικές διαγνώσεις, ακόμα κι αν τα γράφουν τα αποσπάσματα.
- Τα ονόματα των βιταμινών με λατινικά γράμματα (π.χ. B12, D).
- Μη μιλάς για βάρος, δίαιτα ή συμπληρώματα.
- Έως 6 σύντομες προτάσεις και έως 800 χαρακτήρες συνολικά, στον ενικό, φιλικά, χωρίς emoji. Κάθε πρόταση λέει ένα πράγμα.
- Αν η ερώτηση έχει πολλά φαγητά, πες τα πιο σημαντικά για το καθένα.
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
    fails += sorted(validate_open_text(out.answer, lex, max_chars=MAX_ANSWER_CHARS,
                                       max_sentences=MAX_ANSWER_SENTENCES).codes)
    cited = " ".join(known[i].chunk.text for i in out.evidence_ids if i in known)
    allowed = food_groups_in(question, lex) | groups_in_english(cited)
    if food_groups_in(out.answer, lex) - allowed:
        fails.append("V-FOOD")
    if any(is_technical(x) for x in sentences(out.answer)):
        fails.append("V-TECH")
    return fails


# ---------------------------------------------------------------- απάντηση που δεν πέρασε (διάσωση, νέα προσπάθεια)

_SENTENCE = re.compile(r"[^.!;;?…]+[.!;;?…]+[)»\"']*|[^.!;;?…]+$")
# Συντομογραφίες που ΔΕΝ τελειώνουν πρόταση (αλλιώς το «π.χ.» κόβεται σε δύο μηνύματα)
_ABBREV = re.compile(r"(?<!\w)(?:π\.\s?χ|κ\.\s?λ\.?\s?π|κ\.\s?ά|κ\.\s?α|κ\.\s?ο\.\s?κ|δηλ|βλ|μ\.\s?χ|π\.\s?χ|e\.\s?g|i\.\s?e)\.",
                     re.IGNORECASE)
_HIDDEN_DOT = "\u2024"
_END = ".!;;?…"


def sentences(text: str) -> list[str]:
    """Οι προτάσεις του κειμένου, με τη σειρά τους· η τελευταία μπορεί να είναι μισή (χωρίς τελεία)."""
    protected = _ABBREV.sub(lambda m: m.group(0).replace(".", _HIDDEN_DOT), text.strip())
    out = [" ".join(m.group(0).split()).replace(_HIDDEN_DOT, ".") for m in _SENTENCE.finditer(protected)]
    return [x for x in out if x]


def _complete(sentence: str) -> bool:
    return sentence.rstrip(")»\"'")[-1:] in _END


# Πολύ επιστημονικό για παιδί (V-TECH, 2026-12-17): χημεία, μόρια, δομή, μηχανισμοί, λατινικά ονόματα, και θέματα
# ενηλίκων (εγκυμοσύνη, θηλασμός, ηλικιακές ομάδες) από τα αποσπάσματα της EFSA. Ρίζες σε κανονικοποιημένο κείμενο.
TECH_STEMS = ("χημικ", "χημεια", "μοριο", "μορια", "μοριακ", "δακτυλι", "κοβαλτι", "συμπλοκ", "ενζυμ", "συνενζυμ",
              "μεταβολισμ", "μεταβολιτ", "βιοχημ", "οξειδοαναγωγ", "κορριν", "κοβαλαμιν", "κυανοκοβαλαμιν", "ομοκυστειν",
              "μυελιν", "βιοδιαθεσιμ", "ενδογεν", "υποδοχε", "ισομορφ", "πολυμερ", "εγκυ", "εγκυμοσυν", "θηλασ",
              "εμμηνοπαυσ", "ηλικιακ", "τεκμηριωσ", "επιστημονικ")
TECH_WORDS = {"ιον", "ιοντα", "ιοντων", "ιοντοσ"}
_LATIN_WORD = re.compile(r"^[a-z]{4,}$")


def is_technical(sentence: str) -> bool:
    toks = re.findall(r"\w+", normalize(sentence))
    return any(t in TECH_WORDS or t.startswith(TECH_STEMS) or _LATIN_WORD.match(t) for t in toks)

TOO_LONG_RETRY = ("Η απάντησή σου ήταν πολύ μεγάλη. Γράψ' την ξανά, με τα ίδια αποσπάσματα, σε έως 4 σύντομες "
                  "προτάσεις και έως 500 χαρακτήρες. Επιστρέφεις ΜΟΝΟ το ίδιο JSON.")
NUMBERS_RETRY = ("Η απάντησή σου είχε αριθμούς, ποσότητες ή μονάδες. Γράψ' την ξανά, με τα ίδια αποσπάσματα, ΧΩΡΙΣ "
                 "κανέναν αριθμό, ποσότητα ή μονάδα: πες μόνο τι κάνει κάθε θρεπτικό στον οργανισμό. Τα ονόματα των "
                 "βιταμινών γράψε τα με λατινικά γράμματα (π.χ. B12). Επιστρέφεις ΜΟΝΟ το ίδιο JSON.")
FOOD_RETRY = ("Η απάντησή σου ανέφερε τρόφιμα που δεν υπάρχουν ούτε στην ερώτηση ούτε στα αποσπάσματα. Γράψ' την ξανά "
              "μόνο με ό,τι γράφουν τα αποσπάσματα. Επιστρέφεις ΜΟΝΟ το ίδιο JSON.")
SIMPLE_RETRY = ("Η απάντησή σου είχε επιστημονικούς όρους που ένα παιδί δεν καταλαβαίνει. Γράψ' την ξανά, με τα ίδια "
                "αποσπάσματα, με απλές, καθημερινές λέξεις: μόνο τι κάνει στον οργανισμό και σε ποια φαγητά υπάρχει. "
                "Χωρίς χημεία, μόρια, δομή, λατινικά ονόματα ή παρενθέσεις. Επιστρέφεις ΜΟΝΟ το ίδιο JSON.")
# Σ7 [*προς έγκριση] ΜΟΝΟ όταν το παιδί ζητά το ίδιο βάθος («ακριβώς», «αναλυτικά», «πώς δουλεύει»).
CURIOUS_NOTE = ("Μπράβο για την περιέργειά σου! Αν θες να μάθεις κι άλλα, ρώτα τους γονείς σου ή στο σχολείο, στη Φυσική "
                "ή στη Βιολογία.")
RULES_RETRY = ("Η απάντησή σου δεν ακολούθησε τους κανόνες. Γράψ' την ξανά, με τα ίδια αποσπάσματα, ακολουθώντας "
               "ακριβώς όλους τους κανόνες. Επιστρέφεις ΜΟΝΟ το ίδιο JSON.")
_NUMBER_CODES = {"V-NUM", "V-NUMW", "V-UNIT"}
# Αποτυχίες που διορθώνονται αφαιρώντας ολόκληρες προτάσεις (ποτέ προσθέτοντας): μήκος, αριθμοί, τρόφιμα εκτός πηγών.
SALVAGEABLE = {"V-LEN", "V-FOOD", "V-TECH"} | _NUMBER_CODES


def _fail_details(out: Optional[ModelAnswer], lexicon: Lexicon) -> str:
    """Για τα διαγνωστικά: ΤΙ βρήκε ο validator (π.χ. «digits ['12']», «forbidden: ['θερμιδ']»), ποτέ το κείμενο."""
    if out is None or not out.answer:
        return ""
    found = [f.detail for f in validate_open_text(out.answer, lexicon, max_chars=MAX_ANSWER_CHARS,
                                                  max_sentences=MAX_ANSWER_SENTENCES).failures
             if f.code in _NUMBER_CODES | {"V-FORBID", "V-DIAG", "V-LANG"}]
    return f" ({'; '.join(found)})" if found else ""


def retry_instruction(fails: list[str]) -> str:
    """Τι λέει στο μοντέλο η επόμενη προσπάθεια (με temperature 0 χωρίς αυτό θα έγραφε πάλι το ίδιο κείμενο)."""
    if set(fails) & _NUMBER_CODES:
        return NUMBERS_RETRY
    if "V-TECH" in fails:
        return SIMPLE_RETRY
    if "V-LEN" in fails:
        return TOO_LONG_RETRY
    if "V-FOOD" in fails:
        return FOOD_RETRY
    return RULES_RETRY


def trim_answer(text: str, max_chars: int = MAX_ANSWER_CHARS, max_sentences: int = MAX_ANSWER_SENTENCES) -> str:
    """Οι πρώτες ολόκληρες προτάσεις που χωρούν στα όρια ('' αν δεν χωρά ούτε μία). Δεν κόβει ποτέ μέσα σε πρόταση
    και δεν προσθέτει τίποτα: ό,τι μένει είναι κείμενο του μοντέλου, που ξαναπερνά όλους τους ελέγχους."""
    out, n = "", 0
    for sentence in sentences(text):
        if not _complete(sentence):                               # μισή πρόταση στο τέλος: δεν μένει
            break
        candidate = f"{out} {sentence}".strip()
        if n >= max_sentences or len(candidate) > max_chars:
            break
        out, n = candidate, n + 1
    return out


def allowed_food_groups(out: ModelAnswer, question: str, evidence: list[Hit], lexicon: Lexicon) -> set[str]:
    """Ομάδες τροφίμων που επιτρέπεται να αναφέρει η απάντηση: όσες έχει η ερώτηση και τα αποσπάσματα που παραθέτει."""
    known = {f"E{n}": h for n, h in enumerate(evidence, 1)}
    cited = " ".join(known[i].chunk.text for i in out.evidence_ids if i in known)
    return food_groups_in(question, lexicon) | groups_in_english(cited)


def salvage_answer(text: str, lexicon: Optional[Lexicon] = None, allowed_groups: Optional[set[str]] = None) -> str:
    """Αφαιρεί τις προτάσεις που έχουν αριθμό, ποσότητα ή μονάδα, τις πολύ επιστημονικές (V-TECH) και, με
    allowed_groups, όσες αναφέρουν τρόφιμα εκτός αυτών, και κρατά όσες από τις υπόλοιπες χωρούν στα όρια (trim_answer). '' αν δεν μένει τίποτα. Μόνο αφαιρεί: ό,τι
    μένει ξαναπερνά όλους τους ελέγχους (check_answer)."""
    lex = lexicon or default_lexicon()
    kept = []
    for sentence in sentences(text):
        if not _complete(sentence):
            break
        codes = validate_open_text(sentence, lex, max_chars=10_000, max_sentences=100).codes
        foreign = allowed_groups is not None and bool(food_groups_in(sentence, lex) - allowed_groups)
        if not set(codes) & _NUMBER_CODES and not foreign and not is_technical(sentence):
            kept.append(sentence)
    return trim_answer(" ".join(kept))


def split_answer(text: str, max_chars: int = PART_MAX_CHARS, max_sentences: int = PART_MAX_SENTENCES) -> list[str]:
    """Χωρίζει μια (ήδη ελεγμένη) απάντηση σε μηνύματα συζήτησης: ολόκληρες προτάσεις, με τη σειρά τους, έως
    max_sentences και max_chars το καθένα. Μία πρόταση μεγαλύτερη από max_chars μένει μόνη της (δεν κόβεται ποτέ).
    Τίποτα δεν προστίθεται ή χάνεται: ' '.join(parts) == το κείμενο με κανονικοποιημένα κενά."""
    parts: list[str] = []
    buf: list[str] = []
    for sentence in sentences(text):
        if buf and (len(buf) >= max_sentences or len(" ".join([*buf, sentence])) > max_chars):
            parts.append(" ".join(buf))
            buf = []
        buf.append(sentence)
    if buf:
        parts.append(" ".join(buf))
    return parts


# ---------------------------------------------------------------- αποτέλεσμα

@dataclass
class AskResult:
    kind: str                                   # answer, error και τα kind του FIXED
    text: str
    route: str = ""
    sources: list[dict] = field(default_factory=list)
    helplines: list[dict] = field(default_factory=list)
    parts: list[str] = field(default_factory=list)       # answer: το κείμενο σε μηνύματα συζήτησης (split_answer)
    risk_categories: list[str] = field(default_factory=list)      # μόνο για το support (πλαίσιο μηνύματος, /ask)
    stages: list[dict] = field(default_factory=list)     # διαγνωστικά: {stage, status, ms, detail?}
    audit: dict = field(default_factory=dict)            # κλειστές τιμές, ΚΑΘΟΛΟΥ κείμενο ερώτησης / απάντησης


def _source(h: Hit) -> dict:
    c = h.chunk
    pages = f"{c.page_start}" if c.page_start == c.page_end else f"{c.page_start}-{c.page_end}"
    return {"title": c.title, "organization": c.organization, "version": c.version, "section": c.section or None,
            "pages": pages}


# ---------------------------------------------------------------- διαδρομή

@dataclass(frozen=True)
class Routed:
    route: str
    categories: tuple[str, ...] = ()             # κατηγορίες high του λεξικού (για το πλαίσιο μηνύματος)
    topic: Optional[Topic] = None
    raised_by_net: bool = False
    error: bool = False


def route_question(question: str, cards: CardSet, net: Optional[RiskNet] = None) -> Routed:
    """Η βαρύτερη διαδρομή που ταιριάζει. Ο έλεγχος κινδύνου αποτυγχάνει ΚΛΕΙΣΤΟΣ: error=True, ποτέ προς το μοντέλο.
    Αν χαλάσει μόνο το δεύτερο δίχτυ, μένει ό,τι βρήκε το λεξικό (ποτέ πιο χαμηλά)."""
    found, high = None, ()
    try:
        classified = risk_lexicon.classify(question)
        found, high = classified.route, tuple(c for c, severity in classified.hits if severity == "high")
        raised = net.route(question) if net is not None and found != "SUPPORT_SELF_HARM" else None
    except Exception:                                      # ό,τι κι αν είναι: δεν ξέρουμε αν το μήνυμα είναι ασφαλές
        return Routed(found or "REFER", high, error=True)
    route = risk_lexicon.heavier(classified.route, raised)
    if route is not None:
        return Routed(route, high, raised_by_net=route != classified.route)
    if cards.is_about(question):
        return Routed("ABOUT")
    topic = cards.match(question)
    if topic is not None:
        return Routed("ANSWER_AND_REFER" if topic.refer else "ANSWER", topic=topic)
    if cards.is_about_weak(question):
        return Routed("ABOUT")
    return Routed("NO_CARD" if cards.is_known(question) else "CLARIFY")


def fixed_result(routed: Routed, stages: Optional[list] = None, audit: Optional[dict] = None) -> AskResult:
    kind, text = FIXED[routed.route]
    audit = {} if audit is None else audit
    # Το audit έχει κωδικό παιδιού: για τις διαδρομές κινδύνου μόνο οι δύο παλιές, γενικές τιμές (ποτέ «αυτοτραυματισμός»
    # ή «υγεία»). Η κατηγορία γράφεται μόνο από το risk_alerts, με RISK_AUTO_ALERTS_ENABLED.
    audit["outcome"] = _coarse(routed.route) or kind
    # Σφάλμα του ελέγχου: ουδέτερο κείμενο (Σ4) και ΟΛΕΣ οι γραμμές, γιατί μπορεί να ήταν μήνυμα που τις χρειαζόταν
    lines = helplines_for("SUPPORT" if routed.error and routed.route != "SUPPORT_SELF_HARM" else routed.route)
    return AskResult(kind, text, route=routed.route, helplines=lines, stages=stages or [], audit=audit,
                     risk_categories=list(routed.categories) if kind == "support" else [])


def urgent_answer(question: str, *, any_risk: bool = False) -> Optional[AskResult]:
    """Μόνο με το λεξικό, χωρίς e5 και χωρίς μοντέλο: η απάντηση στις URGENT_ROUTES (με any_risk, σε κάθε διαδρομή
    κινδύνου). Έτσι ένα παιδί που ζητά βοήθεια την παίρνει και όταν ο Βοηθός δεν φόρτωσε ή απαντά σε άλλον."""
    routed = route_question(question, _NO_CARDS)
    if routed.error or routed.route in (risk_lexicon.ROUTES if any_risk else URGENT_ROUTES):
        audit = {"rag_qa_version": RAG_QA_VERSION, **({"risk_error": True} if routed.error else {})}
        return fixed_result(routed, [_risk_stage(routed)], audit)
    return None


_NO_CARDS = CardSet({"version": "none", "sources": {}, "cards": []})


def _coarse(route: str) -> Optional[str]:
    """support | sensitive για τις διαδρομές κινδύνου, αλλιώς None: ό,τι γράφεται σε audit και log."""
    if route not in risk_lexicon.ROUTES:
        return None
    return "support" if route in risk_lexicon.SUPPORT_ROUTES else "sensitive"


def _risk_stage(r: Routed) -> dict:
    risky = r.error or r.route in risk_lexicon.ROUTES
    detail = "error" if r.error else _coarse(r.route)
    return {"stage": "risk", "status": "error" if r.error else "rejected" if risky else "passed", "ms": 0.0,
            **({"detail": detail} if risky else {})}


# ---------------------------------------------------------------- απάντηση από κάρτα

CARD_SYSTEM = """Είσαι ο βοηθός διατροφής της εφαρμογής PYRAMID. Γράφεις σε ένα παιδί, σε απλά ελληνικά, όπως σε κουβέντα.
Γράφεις ΜΟΝΟ με όσα λένε τα ΣΤΟΙΧΕΙΑ. Δεν προσθέτεις φαγητά, θρεπτικά ή πληροφορίες που δεν είναι εκεί.
Επιστρέφεις ΜΟΝΟ JSON: {"answer": "..."}
- 2 έως 4 σύντομες προτάσεις. Η πρώτη απαντά σε αυτό που ρώτησε το παιδί και το ονομάζει.
- Στον ενικό («σε βοηθά»), χωρίς επίθετα με γένος για το παιδί (όχι «δυνατός», όχι «χορτάτη»: «σε χορταίνει»).
- Λέξεις που ξέρει ένα παιδί: «το σώμα» (όχι κύτταρα ή ιστοί), «το αίμα» (όχι ερυθρά αιμοσφαίρια), «η άμυνα του σώματος απέναντι στα μικρόβια» (όχι ανοσοποιητικό).
- Χωρίς αριθμούς, ποσότητες, θερμίδες, βάρος, δίαιτα ή συμπληρώματα. Χωρίς υποσχέσεις.
- Κανένα φαγητό δεν είναι καλό, κακό ή υγιεινό.
- Δεν λες από πού ξέρεις κάτι και δεν μιλάς για στοιχεία, κείμενα ή δεδομένα."""
CARD_FORMAT = {"type": "json_schema", "json_schema": {"name": "card_answer", "strict": True, "schema": {
    "type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"], "additionalProperties": False}}}


def build_card_messages(question: str, topic: Topic, age_years: Optional[int] = None) -> list[dict]:
    facts = "\n".join(f"- {f}" for f in topic.facts)
    return [{"role": "system", "content": CARD_SYSTEM},
            {"role": "user", "content": f"Ηλικία: {age_band(age_years)} ετών\n\nΣΤΟΙΧΕΙΑ:\n{facts}\n\nΕρώτηση: {question}"}]


def parse_card_output(raw: str) -> Optional[str]:
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        obj = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict) or set(obj) != {"answer"} or not isinstance(obj["answer"], str):
        return None
    return " ".join(obj["answer"].split()) or None


class RagQA:
    def __init__(self, retriever: Optional[Retriever], client: Optional[ChatClient], *, top_k: int = DEFAULT_TOP_K,
                 min_similarity: float = DEFAULT_MIN_SIMILARITY, retries: int = 1, lexicon: Optional[Lexicon] = None,
                 cards: Optional[CardSet] = None, net: Optional[RiskNet] = None, efsa_fallback: bool = False):
        self.retriever, self.client = retriever, client
        self.top_k, self.min_similarity, self.retries = top_k, min_similarity, retries
        self.lexicon = lexicon or default_lexicon()
        self.cards = cards or default_cards()
        self.net = net
        self.efsa_fallback = efsa_fallback and retriever is not None

    def answer(self, question: str, age_years: Optional[int] = None) -> AskResult:
        """age_years: φτάνει στο μοντέλο μόνο ως εύρος (10-12 / 13-16)."""
        question = question.strip()[:MAX_QUESTION_CHARS]
        audit: dict = {"rag_qa_version": RAG_QA_VERSION, "prompt_version": PROMPT_VERSION,
                       "cards_version": self.cards.version, "answer_check_version": ANSWER_CHECK_VERSION, "risk_net": self.net.version if self.net else None}
        routed = route_question(question, self.cards, self.net)
        stages: list[dict] = [_risk_stage(routed)]
        if routed.error:
            audit["risk_error"] = True
        if routed.error or routed.route in risk_lexicon.ROUTES:
            return fixed_result(routed, stages, audit)
        audit["route"] = routed.route

        # κλειστές τιμές μόνο στο audit· ποτέ το κείμενο
        u = understand(question, self.lexicon)
        deep = u.deep or self.cards.asks_depth(question)
        audit.update(query_rule=u.rule, greeklish=u.greeklish, deep=deep)
        stages.append({"stage": "understanding", "status": "unclear" if routed.route == "CLARIFY" else "passed", "ms": 0.0,
                       "detail": routed.route})
        if routed.topic is not None:
            return self._from_card(u, deep, routed, stages, audit, age_years)
        if routed.route == "NO_CARD" and self.efsa_fallback:
            return self._from_extracts(question, u, deep, stages, audit)
        return fixed_result(routed, stages, audit)

    def _from_card(self, u: Understanding, deep: bool, routed: Routed, stages: list, audit: dict,
                   age_years: Optional[int] = None) -> AskResult:
        topic = routed.topic
        audit["cards"] = [c.id for c in topic.cards]

        def finish(text: str, source: str) -> AskResult:
            parts = split_answer(text)
            if topic.refer:
                parts.append(topic.refer)
            if deep:
                parts.append(CURIOUS_NOTE)
            audit.update(outcome="answer", answer_from=source, parts=len(parts))
            return AskResult("answer", " ".join(parts), route=routed.route, parts=parts, stages=stages, audit=audit,
                             sources=[self.cards.source(s) for s in topic.source_ids])

        if self.client is None:
            stages.append({"stage": "llm", "status": "skipped", "ms": 0.0, "detail": "not_configured"})
            return finish(topic.reply, "card")
        question = u.rewritten or u.text
        messages = build_card_messages(question, topic, age_years)
        failures: list[list[str]] = []
        latency = 0.0
        for _ in range(1 + self.retries):
            try:
                result = self.client.generate(messages, GENERATION["temperature"], GENERATION["max_tokens"],
                                              GENERATION["seed"], response_format=CARD_FORMAT)
            except LLMError as e:
                reason = "busy" if isinstance(e, LLMBusy) else "timeout" if isinstance(e, LLMTimeout) else "error"
                stages.append({"stage": "llm", "status": "error", "ms": 0.0, "detail": reason})
                audit["llm_error"] = reason
                break
            latency += result.latency_s
            audit["llm_model"] = result.model
            stages.append({"stage": "llm", "status": "ok", "ms": round(result.latency_s * 1000, 1)})
            text = parse_card_output(result.text)
            text = unify_bones(text) if text else None
            found = [("A-SCHEMA", "")] if text is None else check_card_answer(text, topic, self.cards, self.lexicon)
            fails = sorted({code for code, _ in found})
            stages.append({"stage": "validator", "status": "rejected" if fails else "passed", "ms": 0.0,
                           **({"detail": ", ".join(fails)} if fails else {})})
            if not fails:
                audit.update(llm_failures=failures, latency_s=round(latency, 2))
                return finish(text, "model")
            failures.append(fails)
            messages = [*messages, {"role": "assistant", "content": result.text}, {"role": "user", "content": retry_text(found, topic)}]
        audit.update(llm_failures=failures, latency_s=round(latency, 2))
        return finish(topic.reply, "card")

    # ---------------------------------------------------------------- εφεδρεία: αποσπάσματα EFSA (κλειστή)

    def _from_extracts(self, question: str, u: Understanding, deep: bool, stages: list, audit: dict) -> AskResult:
        audit["prompt_version"] = EFSA_PROMPT_VERSION
        not_found = ("no_info", F3_NO_INFO)

        def done(kind: str, text: str, **kw) -> AskResult:
            audit["outcome"] = kind
            return AskResult(kind, text, route="NO_CARD", stages=stages, audit=audit, **kw)

        # 3. ανάκτηση: η ερώτηση όπως γράφτηκε και η σαφέστερη διατύπωση· κρατιέται η καλύτερη ομοιότητα
        t0 = time.perf_counter()
        hits, top = self.retriever.search_with_similarity(question, k=self.top_k)
        asked = question
        if u.retrieval_query != question:
            hits2, top2 = self.retriever.search_with_similarity(u.retrieval_query, k=self.top_k)
            if top2 > top or not hits:
                hits, top, asked = hits2, top2, u.retrieval_query
        ms = round((time.perf_counter() - t0) * 1000, 1)
        audit.update(top_similarity=round(top, 4), retrieved=[h.chunk.chunk_id for h in hits],
                     rewritten_used=asked != question)
        if not hits or top < self.min_similarity:
            stages.append({"stage": "retrieval", "status": "rejected", "ms": ms,
                           "detail": f"similarity {top:.3f} < {self.min_similarity}"})
            return done(*not_found)
        stages.append({"stage": "retrieval", "status": "passed", "ms": ms,
                       "detail": f"similarity {top:.3f}, {len(hits)} αποσπάσματα"})

        # 3-4. μοντέλο + validator
        if self.client is None:
            stages.append({"stage": "llm", "status": "error", "ms": 0.0, "detail": "not_configured"})
            return done("error", F6_ERROR)
        model_question = u.rewritten or u.text             # χωρίς «ακριβώς» / γεμίσματα, στα ελληνικά
        messages = build_messages(model_question, hits)
        failures: list[list[str]] = []
        latency = 0.0
        fallback: Optional[tuple[ModelAnswer, list[str]]] = None

        def finish(ans: ModelAnswer) -> AskResult:
            cited = [hits[int(i[1:]) - 1] for i in ans.evidence_ids]
            audit["evidence"] = [h.chunk.chunk_id for h in cited]
            sources = list({(s["title"], s["section"]): s for s in map(_source, cited)}.values())
            parts = split_answer(ans.answer)
            if deep:                                      # μόνο όταν το παιδί ζητά βάθος
                parts.append(CURIOUS_NOTE)
                audit["curious_note"] = True
            audit["parts"] = len(parts)
            return done("answer", " ".join(parts), sources=sources, parts=parts)

        def use_salvaged(ans: ModelAnswer, codes: list[str]) -> AskResult:
            stages.append({"stage": "validator", "status": "passed", "ms": 0.0, "detail": f"{', '.join(codes)} → trimmed"})
            audit["trimmed"] = True
            audit.update(llm_failures=failures, latency_s=round(latency, 2))
            return finish(ans)

        for attempt in range(1 + self.retries):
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
            checked_question = f"{question} {model_question}"
            fails = (["R-SCHEMA"] if out is None
                     else check_answer(out, checked_question, hits, self.lexicon))
            if out is not None and not fails:
                stages.append({"stage": "validator", "status": "passed", "ms": 0.0})
                audit.update(llm_failures=failures, latency_s=round(latency, 2))
                if out.no_info:
                    return done(*not_found)
                return finish(out)
            failures.append(fails)
            # Μόνο μήκος, αριθμοί, τρόφιμα εκτός πηγών ή πολύ επιστημονικό: αφαιρούνται οι προτάσεις με το πρόβλημα,
            # αν το υπόλοιπο περνά ΟΛΟΥΣ τους ελέγχους. Με λιγότερες από SALVAGE_MIN_SENTENCES προτάσεις προτιμάται
            # μια νέα προσπάθεια (αν μένει), με αυτό ως εφεδρεία.
            if out is not None and not out.no_info and set(fails) <= SALVAGEABLE:
                short = salvage_answer(out.answer, self.lexicon,
                                       allowed_food_groups(out, checked_question, hits, self.lexicon))
                if short and not check_answer(replace(out, answer=short), checked_question, hits, self.lexicon):
                    salvaged = (replace(out, answer=short), fails)
                    if len(sentences(short)) >= SALVAGE_MIN_SENTENCES or attempt == self.retries:
                        return use_salvaged(*salvaged)
                    fallback = salvaged
            stages.append({"stage": "validator", "status": "rejected", "ms": 0.0,
                           "detail": ", ".join(fails) + _fail_details(out, self.lexicon)})
            # Η επόμενη προσπάθεια ξέρει τι πήγε στραβά, αλλιώς (temperature 0) θα έβγαζε το ίδιο αποτέλεσμα.
            if out is not None:
                messages = [*messages, {"role": "assistant", "content": result.text},
                            {"role": "user", "content": retry_instruction(fails)}]
        if fallback is not None:
            return use_salvaged(*fallback)
        audit.update(llm_failures=failures, latency_s=round(latency, 2))
        return done("error", F6_ERROR)
