"""
ai_pipeline/presentation/safety_validator.py — Βήμα 4.2: έλεγχος κάθε κειμένου πριν φτάσει στο παιδί.

ΑΠΟΚΛΙΣΗ ΑΠΟ ΤΟ final_plan (τεκμηριωμένη):
Το πλάνο ελέγχει ότι οι αριθμοί intake/target ΕΜΦΑΝΙΖΟΝΤΑΙ στο κείμενο. Στη Φάση 2 αποφασίσαμε
ότι αριθμοί δεν φτάνουν στο παιδί (μένουν στα research_values· η EFSA: «DRVs are not nutrient
goals for individuals»). Άρα εδώ ο έλεγχος είναι ο αντίστροφος: ΚΑΝΕΝΑΣ αριθμός.

Ο validator είναι ντετερμινιστικός και ελέγχει ΚΑΘΕ κείμενο, και τα σταθερά (ώστε ένα λάθος στο
CSV να πιάνεται στα tests) και την έξοδο του Krikri (Κανόνας 4). Αν αποτύχει -> σταθερό κείμενο·
αν αποτύχει και αυτό -> κανένα μήνυμα.

Έλεγχοι (κωδικοί στο audit):
  V-SAFETY        ενεργός κίνδυνος (safety_rules): τίποτα για πρόσληψη στο παιδί
  V-STATUS        κατάσταση που δεν παρουσιάζεται (π.χ. insufficient_data)
  V-EMPTY         κενό κείμενο
  V-LEN           πάνω από MAX_CHARS χαρακτήρες ή MAX_SENTENCES προτάσεις
  V-LANG          όχι κυρίως ελληνικά
  V-LINK          σύνδεσμος ή email
  V-NUM           ψηφία (εκτός από το όνομα του θρεπτικού, π.χ. B12), ή σύμβολο %
  V-NUMW          αριθμητικό ολογράφως (δύο, δέκα, μισό...)
  V-UNIT          μονάδα μέτρησης (mg, γραμμάρια, λίτρα...), οικιακή μονάδα (ποτήρι, κουταλιά, μερίδα...) ή
                  συχνότητα («την ημέρα», «φορές»)
  V-FORBID        όροι για βάρος, θερμίδες, δίαιτα, διαιτολόγιο, διατροφικό πλάνο, στέρηση ή ηθικοποίηση
                  φαγητού· προσφώνηση («φίλε») ή διπλό γένος για τον αναγνώστη («δυνατός/ή»)
  V-EMOJI         emoji ή εικονίδιο
  V-DIAG          διαγνωστική ή ιατρική γλώσσα (έλλειψη, αναιμία, συμπλήρωμα...)
  V-DIR           λάθος κατεύθυνση (π.χ. «λιγότερο» σε κανόνα «περισσότερο»)
  V-NUTR-MISSING  δεν αναφέρεται το θρεπτικό της απόφασης
  V-NUTR-OTHER    αναφέρεται άλλο θρεπτικό
  V-NUTR-UNKNOWN  θρεπτικό χωρίς ελληνικό όνομα στο λεξικό (δεν μπορεί να ελεγχθεί)
  V-FOOD          τρόφιμο εκτός των ομάδων που δόθηκαν στο prompt (prompts.allowed_food_groups)
  V-FOOD-MISSING  δόθηκαν ομάδες τροφίμων και το κείμενο δεν αναφέρει καμία

Τα μοτίβα του nutrient_names_el.csv ταιριάζουν ΜΟΝΟ στην αρχή λέξης: το «σαλάτα» δεν είναι «αλάτι».
Τα θέματα του food_groups.csv ταιριάζουν στην αρχή λέξης. Όσα μπερδεύονται με άλλη συνηθισμένη λέξη ταιριάζουν
ΜΟΝΟ σε ολόκληρη λέξη (_WHOLE_WORD): το «χορταστικό» δεν είναι «χόρτα». Τα σκέτα «λιπαρά» είναι θρεπτικό
(V-NUTR-OTHER), όχι τροφή· τα «λιπαρά ψάρια» αναγνωρίζονται από το «ψάρια».

ΓΝΩΣΤΟΣ ΠΕΡΙΟΡΙΣΜΟΣ: ο έλεγχος V-FOOD πιάνει μόνο τρόφιμα που υπάρχουν στις λέξεις-κλειδιά του
food_groups.csv. Ένα τρόφιμο εκτός λεξικού (π.χ. «σοκολάτα») δεν ανιχνεύεται. Γι' αυτό το prompt
του Krikri (4.1) ζητά ρητά μόνο τα τρόφιμα της απόφασης, και τα 100+ test cases του 7.1
μετρούν πόσο συχνά συμβαίνει. Το ίδιο ισχύει για το V-FOOD-MISSING: μετρούν μόνο οι λέξεις-κλειδιά των ομάδων.

0.4 (2026-12-30, μετά τον έλεγχο του γιατρού):
  V-PLURAL  «Συνεχίστε», «Συνεχίζουμε»       V-GENDER  επίθετο με γένος για το παιδί («δυνατός θα γίνεις»)
  V-PROMISE υπόσχεση («φαντάσου πόσο…»)       V-JUDGE   «υγιεινά φαγητά»           V-GRAMMAR λάθος γένος
  V-CLAIM   αλλαγή ή προσπάθεια που δεν μετρήθηκε («έχεις καταφέρει να μειώσεις»)
  V-COOK    «που φτιάχνεις εσύ»               V-STATE   «χωρίς συμπέρασμα»: κάτι για όσα ήδη τρώει το παιδί
  V-KEEP    το σταθερό κείμενο λέει για τα κόκαλα (βιταμίνη D) και το μήνυμα όχι
"""
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from rule_engine.models import IntakeStatus, RuleDecision
from rule_engine.safety_rules import SafetyDecision

from ai_pipeline.text.child_language import language_failures

from .lexicon import Lexicon, Term, default_lexicon, normalize, tokens
from .prompts import allowed_food_groups

VALIDATOR_VERSION = "0.4"
MAX_CHARS = 300          # ΠΡΟΣΧΕΔΙΟ
MAX_SENTENCES = 3        # ΠΡΟΣΧΕΔΙΟ
MIN_GREEK_RATIO = 0.9    # ΠΡΟΣΧΕΔΙΟ: ποσοστό ελληνικών γραμμάτων

# Καταστάσεις που μπορούν να φτάσουν στο παιδί (ίδιες με recommendations.select_daily_feedback)
PRESENTABLE_STATUSES = frozenset({
    IntakeStatus.LIKELY_INADEQUATE, IntakeStatus.UNCERTAIN, IntakeStatus.NO_CONCLUSION,
    IntakeStatus.ABOVE_REFERENCE, IntakeStatus.LIKELY_ADEQUATE,
})
INCREASE_STATUSES = frozenset({IntakeStatus.LIKELY_INADEQUATE, IntakeStatus.UNCERTAIN, IntakeStatus.NO_CONCLUSION})

MUST_SAY_BONES = frozenset({"vitamin_d"})    # ό,τι ζήτησε ο γιατρός να μη χάνεται από το σταθερό κείμενο

_GREEK = re.compile(r"[Ͱ-Ͽἀ-῿]")
_SENTENCE_END = re.compile(r"[.!;;?…]+")
_LINK = re.compile(r"https?://|www\.|@")
# Εικονίδια, σύμβολα (☀ ✓ ❤ ⭐ ⏰), και ό,τι γίνεται emoji με variation selector ή keycap
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u20E3]")
# Διπλό γένος σε κανονικοποιημένο κείμενο: «δυνατός/ή», «γεμάτος/η», «ωραίος / -α», «έτοιμη/ος». Πιάνει και «και/ή».
_DOUBLE_GENDER = re.compile(r"\w+\s*/\s*-?\s*(?:η|α|οσ)(?!\w)")
# ΠΡΟΣΧΕΔΙΟ (K3b): θέμα του food_groups.csv -> οι ολόκληρες λέξεις που είναι τρόφιμο (κανονικοποιημένες).
# Δεξιά, η λέξη με την οποία μπερδεύεται το θέμα. None: το θέμα μόνο του δεν είναι ποτέ τρόφιμο.
_WHOLE_WORD: dict[str, Optional[re.Pattern]] = {
    "χορτ": re.compile(r"χορτ(?:ο|α|ου|ων|αρικ\w+|οπιτ\w+|οσουπ\w+)"),              # χορταστικό, χορταίνω
    "αυγ": re.compile(r"αυγ(?:ο|α|ου|ων|ουλ\w+|ολεμον\w+|οφετ\w+)"),                # Αύγουστος, αυγή
    "καροτ": re.compile(r"καροτ(?:ο|α|ου|ων|ακι\w*|οσουπ\w+|οσαλατ\w+|οκεικ|οπιτ\w+)"),  # καρότσι
    "αρνι": re.compile(r"αρνι(?:α|ου|ων|σι\w+)?"),                                   # αρνιέμαι
    "βρωμ": re.compile(r"βρωμησ?"),                                                  # βρώμικο
    "ροκα": re.compile(r"ροκασ?"),                                                   # ροκανίζω
    "φακε": re.compile(r"φακεσ"),                                                    # φάκελος
    "λιπαρ": None,                                                                   # λιπαρά = θρεπτικό
}
_OILY_FISH = re.compile(r"(?<!\w)λιπαρ\w*\s+(?=ψαρ)")


@dataclass(frozen=True)
class Failure:
    code: str
    detail: str


@dataclass(frozen=True)
class ValidationResult:
    failures: tuple[Failure, ...]
    validator_version: str = VALIDATOR_VERSION

    @property
    def passed(self) -> bool:
        return not self.failures

    @property
    def codes(self) -> set[str]:
        return {f.code for f in self.failures}


def _hits(terms: tuple[Term, ...], norm: str, toks: list[str]) -> list[str]:
    out = []
    for t in terms:
        if t.match == "token" and t.term in toks:
            out.append(t.term)
        elif t.match == "stem" and any(tok.startswith(t.term) for tok in toks):
            out.append(t.term)
        elif t.match == "phrase" and re.search(r"(?<!\w)" + re.escape(t.term), norm):
            out.append(t.term)
    return out


def _is_food(token: str, stems: set[str]) -> bool:
    for stem in stems:
        if stem not in _WHOLE_WORD:
            if token.startswith(stem):
                return True
        elif _WHOLE_WORD[stem] is not None and _WHOLE_WORD[stem].fullmatch(token):
            return True
    return False


@lru_cache(maxsize=None)
def _at_word_start(pattern: re.Pattern) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{pattern.pattern})", pattern.flags)


def validate_child_text(text: str, decision: RuleDecision, lexicon: Optional[Lexicon] = None,
                        safety: Optional[SafetyDecision] = None) -> ValidationResult:
    lex = lexicon or default_lexicon()
    fails: list[Failure] = []

    def fail(code: str, detail: str) -> None:
        fails.append(Failure(code, detail))

    if safety is not None and safety.suppress:
        fail("V-SAFETY", f"safety rules {list(safety.rule_ids)} suppress intake feedback")
    if decision.status not in PRESENTABLE_STATUSES:
        fail("V-STATUS", f"status '{decision.status.value}' is never shown to the child")
    if not text or not text.strip():
        fail("V-EMPTY", "empty text")
        return ValidationResult(tuple(fails))

    if len(text) > MAX_CHARS:
        fail("V-LEN", f"{len(text)} chars > {MAX_CHARS}")
    sentences = [s for s in _SENTENCE_END.split(text) if s.strip()]
    if len(sentences) > MAX_SENTENCES:
        fail("V-LEN", f"{len(sentences)} sentences > {MAX_SENTENCES}")
    if _LINK.search(text):
        fail("V-LINK", "link or email address")
    emoji = _EMOJI.findall(text)
    if emoji:
        fail("V-EMOJI", f"emoji {[f'U+{ord(c):04X}' for c in emoji]}")

    norm = normalize(text)
    own = lex.nutrients.get(decision.nutrient_id)
    if own is None:
        fail("V-NUTR-UNKNOWN", f"no entry for '{decision.nutrient_id}' in nutrient_names_el.csv")
        rest = norm
    else:
        own_pattern = _at_word_start(own.pattern)
        if not own_pattern.search(norm):
            fail("V-NUTR-MISSING", f"'{own.name_el}' not mentioned")
        rest = own_pattern.sub(" ", norm)   # το όνομα του θρεπτικού (π.χ. «βιταμίνη B12») εξαιρείται από V-NUM/V-LANG

    # Γλώσσα
    letters = [c for c in rest if c.isalpha()]
    if letters:
        ratio = sum(1 for c in letters if _GREEK.match(c)) / len(letters)
        if ratio < MIN_GREEK_RATIO:
            fail("V-LANG", f"greek letters {ratio:.0%} < {MIN_GREEK_RATIO:.0%}")

    # Αριθμοί
    digits = re.findall(r"\d+", rest)
    if digits:
        fail("V-NUM", f"digits {digits}")
    if "%" in rest or "‰" in rest:
        fail("V-NUM", "percent sign")
    toks = tokens(norm)
    rest_toks = tokens(rest)
    for category, code in (("number_word", "V-NUMW"), ("unit", "V-UNIT"),
                           ("forbidden", "V-FORBID"), ("diagnostic", "V-DIAG")):
        found = _hits(lex.terms_of(category), rest, rest_toks)
        if found:
            fail(code, f"{category}: {found}")
    double_gender = _DOUBLE_GENDER.findall(norm)
    if double_gender:
        fail("V-FORBID", f"double gender {double_gender}")

    fails.extend(Failure(code, detail) for code, detail in language_failures(text))
    for category, code in (("claim", "V-CLAIM"), ("cook", "V-COOK"),
                           *([("already", "V-STATE")] if decision.status is IntakeStatus.NO_CONCLUSION else [])):
        found = _hits(lex.terms_of(category), norm, toks)
        if found:
            fail(code, f"{category}: {found}")
    if decision.nutrient_id in MUST_SAY_BONES and not any(t.startswith(("κοκαλ", "κοκκαλ")) for t in toks):
        fail("V-KEEP", "the fixed text says it helps the bones")

    # Κατεύθυνση
    if decision.status in INCREASE_STATUSES:
        wrong = _hits(lex.terms_of("reduce"), norm, toks)
    elif decision.status is IntakeStatus.ABOVE_REFERENCE:
        wrong = _hits(lex.terms_of("increase"), norm, toks)
    elif decision.status is IntakeStatus.LIKELY_ADEQUATE:
        wrong = _hits(lex.terms_of("reduce") + lex.terms_of("increase"), norm, toks)
    else:
        wrong = []
    if wrong:
        fail("V-DIR", f"direction words {wrong} for status '{decision.status.value}'")

    # Άλλα θρεπτικά
    others = [n.nutrient_id for nid, n in lex.nutrients.items()
              if nid != decision.nutrient_id and _at_word_start(n.pattern).search(rest)]
    no_oily = _OILY_FISH.sub("", rest)                     # «λιπαρά ψάρια» = τρόφιμο· τα σκέτα «λιπαρά» = άλλο θρεπτικό
    others += _hits(lex.terms_of("other_nutrient"), no_oily, tokens(no_oily))
    if not decision.nutrient_id.startswith("vitamin_") and any(t.startswith("βιταμιν") for t in rest_toks):
        others.append("βιταμιν*")
    if others:
        fail("V-NUTR-OTHER", f"other nutrients {sorted(set(others))}")

    # Ομάδες τροφίμων: ακριβώς όσες είδε το Krikri στο prompt
    groups = allowed_food_groups(decision)
    allowed = {s for g in groups if g in lex.food_groups for s in lex.food_groups[g].stems}
    all_stems = {s for g in lex.food_groups.values() for s in g.stems}
    outside = sorted({tok for tok in toks if _is_food(tok, all_stems) and not _is_food(tok, allowed)})
    if outside:
        fail("V-FOOD", f"foods outside prompt groups {outside}")
    if groups and not any(_is_food(tok, allowed) for tok in toks):
        fail("V-FOOD-MISSING", f"no food from {list(groups)}")

    return ValidationResult(tuple(fails))


# ---------------------------------------------------------------- ελεύθερο κείμενο (Βοηθός, RAG 5.2)

# Ονόματα θρεπτικών με γράμμα + ψηφία: δεν είναι ποσότητες (V-NUM). Βιταμίνες με λατινικά ΚΑΙ με ελληνικά γράμματα
# (το Krikri γράφει «Β12», «Β6», «Κ2» με ελληνικό Β/Κ· 2026-12-17), με ή χωρίς παύλα (B-12), και ωμέγα-3 / -6 / -9.
_VITAMIN_CODE = re.compile(r"(?<!\w)(?:[abcdekαβεκ](?:-?\d{1,2})?|(?:ωμεγα|omega|ω)[- ]?[369])(?!\w)")


def food_groups_in(text: str, lexicon: Optional[Lexicon] = None) -> set[str]:
    """Οι ομάδες τροφίμων του food_groups.csv που αναφέρει ένα ελληνικό κείμενο (ίδια λογική με το V-FOOD)."""
    lex = lexicon or default_lexicon()
    toks = tokens(normalize(text))
    return {gid for gid, g in lex.food_groups.items() if any(_is_food(tok, set(g.stems)) for tok in toks)}


def validate_open_text(text: str, lexicon: Optional[Lexicon] = None, max_chars: int = 350,
                       max_sentences: int = MAX_SENTENCES) -> ValidationResult:
    """Οι έλεγχοι του validate_child_text που δεν εξαρτώνται από μια απόφαση του rule engine: κενό, μήκος, σύνδεσμοι,
    emoji, γλώσσα, αριθμοί (V-NUM, V-NUMW, V-UNIT), απαγορευμένοι όροι, διαγνωστική γλώσσα, διπλό γένος.
    Για απαντήσεις του Βοηθού (ai_pipeline/rag/rag_qa.py). Τα τρόφιμα ελέγχονται εκεί, απέναντι στα αποσπάσματα."""
    lex = lexicon or default_lexicon()
    fails: list[Failure] = []

    def fail(code: str, detail: str) -> None:
        fails.append(Failure(code, detail))

    if not text or not text.strip():
        return ValidationResult((Failure("V-EMPTY", "empty text"),))
    if len(text) > max_chars:
        fail("V-LEN", f"{len(text)} chars > {max_chars}")
    sentences = [s for s in _SENTENCE_END.split(text) if s.strip()]
    if len(sentences) > max_sentences:
        fail("V-LEN", f"{len(sentences)} sentences > {max_sentences}")
    if _LINK.search(text):
        fail("V-LINK", "link or email address")
    emoji = _EMOJI.findall(text)
    if emoji:
        fail("V-EMOJI", f"emoji {[f'U+{ord(c):04X}' for c in emoji]}")
    norm = normalize(text)
    rest = _VITAMIN_CODE.sub(" ", norm)
    letters = [c for c in rest if c.isalpha()]
    if letters:
        ratio = sum(1 for c in letters if _GREEK.match(c)) / len(letters)
        if ratio < MIN_GREEK_RATIO:
            fail("V-LANG", f"greek letters {ratio:.0%} < {MIN_GREEK_RATIO:.0%}")
    digits = re.findall(r"\d+", rest)
    if digits:
        fail("V-NUM", f"digits {digits}")
    if "%" in rest or "‰" in rest:
        fail("V-NUM", "percent sign")
    rest_toks = tokens(rest)
    for category, code in (("number_word", "V-NUMW"), ("unit", "V-UNIT"),
                           ("forbidden", "V-FORBID"), ("diagnostic", "V-DIAG")):
        found = _hits(lex.terms_of(category), rest, rest_toks)
        if found:
            fail(code, f"{category}: {found}")
    double_gender = _DOUBLE_GENDER.findall(norm)
    if double_gender:
        fail("V-FORBID", f"double gender {double_gender}")
    return ValidationResult(tuple(fails))
