"""
ai_pipeline/rag/rag_qa.py — Βοηθός (Βήμα 5.2, POST /ask): εκπαιδευτική απάντηση από τα αποσπάσματα της βάσης γνώσης.

Ροή (κάθε βήμα μπορεί να σταματήσει τη ροή με σταθερό κείμενο· το παιδί δεν βλέπει ποτέ ακατέργαστη έξοδο μοντέλου):
    1. Λεξικό κινδύνου ΠΡΙΝ από το μοντέλο (notebook v2, #9):
         support   → μήνυμα υποστήριξης + γραμμές βοήθειας (C23)· το μοντέλο δεν καλείται
         sensitive → F5 (βάρος, δίαιτα, συμπληρώματα, δόσεις, διάγνωση)· το μοντέλο δεν καλείται
    2. Κατανόηση (query_understanding.py, 2026-12-17): greeklish → ελληνικά, γεμίσματα, θέμα (τρόφιμο / θρεπτικό, και
       με ορθογραφικά λάθη) και σαφέστερη διατύπωση («Τι έχουν οι φακές» → «Τι θρεπτικά συστατικά έχουν οι φακές…»).
    3. Ανάκτηση (e5 + BM25, RRF) με την ερώτηση και τη διατύπωση· κρατιέται η καλύτερη. Αν η καλύτερη dense ομοιότητα
       < min_similarity → F3 «δεν έχω πληροφορία» ή, αν δεν βρέθηκε θέμα, CLARIFY (το παιδί ρωτιέται τι εννοεί).
    4. Krikri με JSON {answer, evidence_ids, no_info} (σχήμα με enum στα δοσμένα IDs), με τη σαφέστερη διατύπωση.
       no_info χωρίς θέμα → CLARIFY.
    5. Validator: σχήμα, συνέπεια no_info, IDs, έλεγχοι R1 (validate_open_text) και τρόφιμα εκτός τεκμηρίωσης
       (ομάδες τροφίμων της απάντησης ⊆ ομάδες της ερώτησης ∪ ομάδες των αποσπασμάτων που παρατέθηκαν).
       Αποτυχία → μία ακόμη προσπάθεια, μετά F6.
    6. Απάντηση με πηγή (τίτλος, φορέας, έκδοση, ενότητα του αποσπάσματος).

Όλα τα λεξικά, τα κείμενα και τα όρια εδώ είναι ΠΡΟΣΧΕΔΙΟ (R7): θέλουν έγκριση διαιτολόγου / παιδιάτρου, όπως λέει η
docs/project_structure_ai.md §6 (εγκεκριμένες πηγές, pin του e5, ανθρώπινη αξιολόγηση) πριν ενεργοποιηθεί στον πιλότο.
Τίποτα από την ερώτηση δεν γράφεται στο audit· μόνο κλειστές τιμές (κατηγορία, IDs, κωδικοί, χρόνοι).
"""
import json
import re
import time
from dataclasses import dataclass, field, replace
from typing import Optional

from ai_pipeline.presentation.lexicon import Lexicon, default_lexicon, normalize
from ai_pipeline.safety import risk_lexicon
from ai_pipeline.presentation.safety_validator import food_groups_in, validate_open_text
from ai_pipeline.text.krikri_client import ChatClient, LLMBusy, LLMError, LLMTimeout

from .index import Hit
from .query_understanding import Understanding, understand
from .retriever import Retriever

RAG_QA_VERSION = "0.3"
PROMPT_VERSION = "rag-0.2"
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
# [*προς έγκριση] Όταν το παιδί ζητά «ακριβώς» / επιστημονικές λεπτομέρειες ή η απάντηση χρειάστηκε απλοποίηση.
CURIOUS_NOTE = ("Είναι πολύ ωραίο που σε ενδιαφέρει τόσο! Για περισσότερες λεπτομέρειες, ρώτα τον δάσκαλο ή τον "
                "καθηγητή σου στα Φυσικά ή στη Βιολογία: θα χαρούν πολύ με την ερώτησή σου.")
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
    kind: str                                   # answer | no_info | clarify | sensitive | support | error
    text: str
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

        # 2. κατανόηση (κλειστές τιμές μόνο στο audit· ποτέ το κείμενο)
        u = understand(question, self.lexicon)
        audit.update(query_rule=u.rule, query_clear=u.clear, greeklish=u.greeklish)
        stages.append({"stage": "understanding", "status": "passed" if u.clear else "unclear", "ms": 0.0,
                       "detail": u.rule})
        not_found = ("clarify", CLARIFY) if not u.clear else ("no_info", F3_NO_INFO)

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
        audit["deep"] = u.deep
        messages = build_messages(model_question, hits)
        failures: list[list[str]] = []
        latency = 0.0
        fallback: Optional[tuple[ModelAnswer, list[str]]] = None

        def finish(ans: ModelAnswer, simplified: bool) -> AskResult:
            cited = [hits[int(i[1:]) - 1] for i in ans.evidence_ids]
            audit["evidence"] = [h.chunk.chunk_id for h in cited]
            sources = list({(s["title"], s["section"]): s for s in map(_source, cited)}.values())
            parts = split_answer(ans.answer)
            if u.deep or simplified:                      # «ακριβώς» / απλοποιήθηκε: ενθάρρυνση στο τέλος
                parts.append(CURIOUS_NOTE)
                audit["curious_note"] = True
            audit["parts"] = len(parts)
            return done("answer", " ".join(parts), sources=sources, parts=parts)

        def use_salvaged(ans: ModelAnswer, codes: list[str]) -> AskResult:
            stages.append({"stage": "validator", "status": "passed", "ms": 0.0, "detail": f"{', '.join(codes)} → trimmed"})
            audit["trimmed"] = True
            audit.update(llm_failures=failures, latency_s=round(latency, 2))
            return finish(ans, simplified="V-TECH" in codes)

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
                return finish(out, simplified=False)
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
