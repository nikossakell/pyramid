"""
ai_pipeline/rag/query_understanding.py — τι ρωτά το παιδί, πριν από την ανάκτηση (Απόφαση 2026-12-17).

Πρόβλημα: «Τι έχουν οι φακές;» έδινε F3 («δεν έχω αξιόπιστη πληροφορία»), ενώ «Τι θρεπτικά συστατικά έχουν οι φακές;»
απαντιόταν. Η σύντομη, καθημερινή διατύπωση δίνει χαμηλή ομοιότητα με τα αποσπάσματα και κόβεται στο κατώφλι. Ένα παιδί
γράφει επίσης με ορθογραφικά λάθη, σε greeklish ή πολύ σύντομα («φακές;»).

understand(question) -> Understanding, χωρίς μοντέλο:
  1. greeklish → ελληνικά (ai_pipeline/text/child_text.py), για ανάκτηση και prompt·
  2. καθαρισμός από χαιρετισμούς και γεμίσματα («γεια», «ρε», «θέλω να μάθω»)·
  3. θέμα: θρεπτικό συστατικό (nutrient_names_el.csv), τρόφιμο (food_groups.csv, και με φωνητικό κλειδί για τα
     ορθογραφικά λάθη) ή θέμα από μοτίβο ερώτησης («τι έχουν οι Χ», «πες μου για Χ», «είναι καλό το Χ»)·
  4. rewritten: σαφέστερη διατύπωση για την ανάκτηση και για το μοντέλο, π.χ. «Τι θρεπτικά συστατικά έχουν οι φακές
     και τι κάνουν στον οργανισμό;». None όταν η ερώτηση είναι ήδη σαφής (καμία αλλαγή στη συμπεριφορά).
  5. clear: False όταν δεν βρέθηκε κανένα θέμα. Τότε, αν δεν βρεθεί και πληροφορία, ο Βοηθός ζητά διευκρίνιση
     (CLARIFY του rag_qa) αντί για F3.

Όλα τα μοτίβα είναι ΠΡΟΣΧΕΔΙΟ: επέκταση με τις πραγματικές ερωτήσεις του πιλότου (χωρίς να κρατηθεί κείμενο: μόνο οι
κλειστές τιμές του audit, π.χ. rewrite=pattern_food).
"""
import re
from dataclasses import dataclass
from typing import Optional

from ai_pipeline.presentation.lexicon import Lexicon, default_lexicon, normalize, tokens
from ai_pipeline.text.child_text import greek_variants, phonetic

# Γεμίσματα στην αρχή ή στο τέλος της ερώτησης (κανονικοποιημένα, λέξη προς λέξη).
_FILLER_START = tuple(tuple(f.split()) for f in (
    "γεια σου", "γεια", "γειασ", "καλημερα", "καλησπερα", "ρε", "βρε", "ε", "λοιπον", "ωραια", "οκ", "οκει", "ok", "φιλε",
    "θελω να μαθω", "θα ηθελα να μαθω", "ηθελα να ρωτησω", "θελω να ρωτησω", "να ρωτησω", "μια ερωτηση", "ερωτηση",
    "μπορεισ να μου πεισ", "μπορεισ να μου εξηγησεισ", "ξερεισ να μου πεισ", "ξερεισ"))
_FILLER_END = tuple(tuple(f.split()) for f in ("σε παρακαλω", "παρακαλω", "ευχαριστω", "ρε", "βρε", "φιλε"))
_ARTICLES = {"ο", "η", "το", "οι", "τα", "τον", "την", "τη", "του", "τησ", "των", "τουσ", "τισ", "ενα", "μια", "ενασ"}
_FOOD_WORDS = {"φαγητο", "φαγητα", "τροφη", "τροφεσ", "τροφιμο", "τροφιμα", "φρουτο", "φρουτα", "λαχανικο", "λαχανικα"}
_NUTRIENT_HINTS = ("βιταμιν", "πρωτειν", "σιδηρ", "ασβεστ", "ινεσ", "θρεπτικ", "μεταλλ", "υδατανθρακ", "λιπαρ", "ωμεγα",
                   "ψευδαργυρ", "καλιο", "μαγνησι", "ενεργει")

# (όνομα, μοτίβο σε tokens κανονικοποιημένου κειμένου, πρότυπο). {topic} = οι λέξεις του θέματος όπως τις έγραψε το
# παιδί· {verb} = «έχει» / «έχουν» κατά τον αριθμό της ερώτησης.
_PATTERNS: tuple[tuple[str, re.Pattern, str], ...] = (
    ("has", re.compile(r"^(?:τι|τη|τ)\s+(?P<verb>εχει|εχουν|εχουνε|εχι|εχουν μεσα|εχει μεσα|περιεχει|περιεχουν|"
                       r"βαζει|δινει|δινουν|προσφερει|προσφερουν)\s+(?P<topic>.+)$"),
     "Τι θρεπτικά συστατικά {verb} {topic} και τι κάνουν στον οργανισμό;"),
    ("does", re.compile(r"^(?:τι|τη|τ)\s+(?:κανει|κανουν|κανουνε|κανι)\s+(?P<topic>.+?)(?:\s+στον οργανισμο|\s+στο σωμα)?$"),
     "Τι κάνει {topic} στον οργανισμό;"),
    ("good", re.compile(r"^(?:ειναι|ινε|κανει|κανουν)\s+(?:καλ\w*|υγιειν\w*|καλο)\s+(?:να τρωω\s+|να τρωμε\s+)?(?P<topic>.+)$"),
     "Γιατί κάνει καλό στον οργανισμό να τρώω {bare};"),
    ("good_tail", re.compile(r"^(?P<topic>.+?)\s+(?:ειναι|ινε)\s+(?:καλ\w*|υγιειν\w*)(?:\s+για (?:μενα|το σωμα|τον οργανισμο))?$"),
     "Γιατί κάνει καλό στον οργανισμό να τρώω {bare};"),
    ("tell", re.compile(r"^(?:πεσ μου|μιλα μου|εξηγησε μου|εξηγησε|θελω πληροφοριεσ|πληροφοριεσ)\s+(?:για\s+|σχετικα με\s+)?"
                        r"(?P<topic>.+)$"),
     "Τι θρεπτικά συστατικά υπάρχουν στο φαγητό «{bare}» και τι κάνουν στον οργανισμό;"),
    ("why_eat", re.compile(r"^(?:γιατι|γτ)\s+(?:πρεπει\s+)?(?:να\s+)?(?:τρωω|τρωμε|φαω|φαμε|τρωνε)\s+(?P<topic>.+)$"),
     "Γιατί κάνει καλό στον οργανισμό να τρώω {bare};"),
    ("where", re.compile(r"^(?:που|σε ποια|ποια|ποιεσ)\s+(?:βρισκω|βρισκουμε|θα βρω|υπαρχει|υπαρχουν|εχει|εχουν|τροφεσ εχουν|"
                         r"φαγητα εχουν|τροφιμα εχουν)\s+(?P<topic>.+)$"),
     "Σε ποιες τροφές υπάρχει {topic} και τι κάνει στον οργανισμό;"),
)
# Το παιδί ζητά «ακριβώς» / «αναλυτικά» ή επιστημονικές λεπτομέρειες (2026-12-17): ο Βοηθός απαντά απλά και στο τέλος
# το ενθαρρύνει να ρωτήσει τον καθηγητή της Βιολογίας (rag_qa.CURIOUS_NOTE). Τα επιρρήματα αφαιρούνται πριν από τα
# μοτίβα (δεν αλλάζουν το θέμα)· οι λέξεις-θέματα μένουν. Σύγκριση μετά από κανονικοποίηση και σύμπτυξη διπλών γραμμάτων
# (greeklish «akribvws» → «ακριββως»).
_DEEP_ADVERBS = {"ακριβωσ", "αναλυτικα", "λεπτομερωσ", "λεπτομερειακα", "επιστημονικα", "ακριβεια"}
_DEEP_PHRASES = (("με", "λεπτομερειεσ"), ("σε", "βαθοσ"), ("με", "ακριβεια"))
_DEEP_TOPICS = ("χημικ", "χημεια", "μορια", "μοριο", "μοριακ", "δομη", "μηχανισμ", "ενζυμ", "συνενζυμ", "μεταβολισμ",
                "βιοχημ", "οξειδ", "κυτταρικ")
_BARE_FOOD = "Τι θρεπτικά συστατικά υπάρχουν στο φαγητό «{bare}» και τι κάνουν στον οργανισμό;"
_BARE_NUTRIENT = "Γιατί χρειάζεται ο οργανισμός «{bare}» και σε ποιες τροφές υπάρχει;"
# Ερώτηση με δική της δομή («γιατί χρειάζομαι σίδηρο») δεν ξαναγράφεται ως σκέτο θέμα.
_QUESTION_WORDS = {"τι", "γιατι", "γτ", "πωσ", "που", "ποιο", "ποια", "ποιοσ", "ποιεσ", "ποσο", "ποσα", "ποτε", "ειναι",
                   "υπαρχει", "χρειαζομαι", "κανει", "πρεπει", "μπορω"}
# Θέμα χωρίς περιεχόμενο: η ερώτηση δεν είναι σαφής.
_VAGUE = {"κατι", "αυτο", "αυτα", "αυτη", "αυτοσ", "τιποτα", "ολα", "εκεινο", "εκεινα", "οτιδηποτε", "πραγματα", "πραγμα"}
MAX_BARE_WORDS = 3


@dataclass(frozen=True)
class Understanding:
    text: str                    # η ερώτηση στα ελληνικά (μεταγραφή αν ήταν greeklish), χωρίς γεμίσματα
    rewritten: Optional[str]     # σαφέστερη διατύπωση· None αν η ερώτηση είναι ήδη σαφής
    topic: Optional[str]         # οι λέξεις του θέματος όπως γράφτηκαν (για τις προτάσεις διευκρίνισης)
    kind: str                    # food | nutrient | topic | none
    clear: bool                  # βρέθηκε θέμα (τρόφιμο, θρεπτικό ή θέμα από μοτίβο)
    greeklish: bool
    rule: str                    # κλειστή τιμή για το audit: none | pattern_<name> | bare_food | bare_nutrient
    deep: bool = False           # ζητά «ακριβώς» / επιστημονικές λεπτομέρειες

    @property
    def retrieval_query(self) -> str:
        return self.rewritten or self.text


def _strip_fillers(original: str) -> str:
    """Αφαιρεί γεμίσματα από αρχή και τέλος, κρατώντας τη γραφή του παιδιού (τόνους, κεφαλαία) για το υπόλοιπο."""
    words = original.split()
    key = lambda w: normalize(re.sub(r"[^\w]", "", w))          # noqa: E731
    changed = True
    while changed and words:
        changed = False
        for f in sorted(_FILLER_START, key=len, reverse=True):
            if len(words) > len(f) and tuple(key(w) for w in words[:len(f)]) == f:
                words, changed = words[len(f):], True
                break
        for f in sorted(_FILLER_END, key=len, reverse=True):
            if len(words) > len(f) and tuple(key(w) for w in words[-len(f):]) == f:
                tail = re.sub(r"^\w+", "", words[-1])                # κρατά το «;» του τέλους
                words, changed = words[:-len(f)], True
                if tail and words:
                    words[-1] = words[-1].rstrip(",") + tail
                break
    text = " ".join(words).strip(" ,")
    return text or original.strip()


def _stem_hit(tok: str, stem: str) -> bool:
    return tok.startswith(stem) or (len(stem) >= 4 and phonetic(tok).startswith(phonetic(stem)))


def detect(text: str, lexicon: Optional[Lexicon] = None) -> tuple[set[str], set[str]]:
    """(ομάδες τροφίμων, θρεπτικά) που αναφέρει το κείμενο· ανέχεται ορθογραφικά λάθη (φωνητικό κλειδί)."""
    lex = lexicon or default_lexicon()
    norm = normalize(text)
    toks = tokens(norm)
    foods = {gid for gid, g in lex.food_groups.items() if any(_stem_hit(t, s) for t in toks for s in g.stems)}
    nutrients = {nid for nid, n in lex.nutrients.items() if n.pattern.search(norm) or n.pattern.search(phonetic(norm))}
    if not nutrients and any(_stem_hit(t, h) for t in toks for h in _NUTRIENT_HINTS):
        nutrients.add("_general")
    return foods, nutrients


def _verb(norm_verb: str) -> str:
    return "έχουν" if norm_verb.startswith(("εχουν", "περιεχουν", "δινουν", "προσφερουν")) else "έχει"


def _deep_key(word: str) -> str:
    return re.sub(r"(.)\1+", r"\1", normalize(re.sub(r"[^\w]", "", word)))


def _strip_deep(text: str) -> tuple[str, bool]:
    """Αφαιρεί «ακριβώς», «αναλυτικά», «με λεπτομέρειες»… (κρατά το «;» του τέλους)· True αν ζητά λεπτομέρειες."""
    words = text.split()
    keys = [_deep_key(w) for w in words]
    deep = any(k.startswith(_DEEP_TOPICS) for k in keys)
    out: list[str] = []
    i = 0
    while i < len(words):
        phrase = next((ph for ph in _DEEP_PHRASES if tuple(keys[i:i + len(ph)]) == ph), None)
        n = len(phrase) if phrase else 1 if keys[i] in _DEEP_ADVERBS else 0
        if n:
            deep = True
            tail = re.sub(r"^[\w]+", "", words[i + n - 1])
            if tail and out:
                out[-1] += tail
            i += n
            continue
        out.append(words[i])
        i += 1
    return (" ".join(out) if out else text), deep


def understand(question: str, lexicon: Optional[Lexicon] = None) -> Understanding:
    return _understand(question, lexicon)


def _understand(question: str, lexicon: Optional[Lexicon] = None, _depth: int = 0) -> Understanding:
    raw = (question or "").strip()
    variants = greek_variants(raw)
    greeklish = bool(variants)
    text, deep = _strip_deep(_strip_fillers(variants[0] if variants else raw))
    text = _strip_fillers(text)
    words = re.findall(r"\w+", text)                 # η γραφή του παιδιού· 1-1 με τις λέξεις του norm
    norm = " ".join(normalize(w) for w in words)
    foods, nutrients = detect(text, lexicon)
    kind = "nutrient" if nutrients else "food" if foods else "none"

    for name, rx, template in _PATTERNS:
        m = rx.match(norm)
        if not m:
            continue
        first = norm[:m.start("topic")].count(" ")
        topic_words = words[first:first + len(m.group("topic").split())]
        content = [w for w in topic_words if normalize(w) not in _ARTICLES]
        if not content or all(normalize(w) in _VAGUE for w in content):
            return Understanding(text, None, None, "none", False, greeklish, f"vague_{name}", deep)
        topic, bare = " ".join(topic_words), " ".join(content)
        topic_foods, topic_nutrients = detect(topic, lexicon)
        topic_kind = ("nutrient" if topic_nutrients else
                      "food" if topic_foods or normalize(content[0]) in _FOOD_WORDS else "topic")
        # «τι κάνει η βιταμίνη D» και «πού βρίσκω σίδηρο» είναι ήδη σαφείς για την ανάκτηση: καμία αλλαγή
        if name in ("does", "where") and topic_kind == "nutrient":
            return Understanding(text, None, topic, topic_kind, True, greeklish, "none", deep)
        # «Εξήγησέ μου τι κάνει το ασβέστιο»: το θέμα είναι ήδη ερώτηση· κατανόηση της εσωτερικής ερώτησης
        if name == "tell" and normalize(words[first]) in _QUESTION_WORDS and _depth == 0:
            inner = _understand(" ".join(words[first:]) + ("" if text.rstrip()[-1:] in ";?" else ";"), lexicon, 1)
            return Understanding(text, inner.rewritten or inner.text, inner.topic, inner.kind, inner.clear, greeklish,
                                 inner.rule if inner.rule != "none" else "pattern_tell_question", deep or inner.deep)
        rewritten = template.format(topic=topic, bare=bare, verb=_verb(m.groupdict().get("verb") or ""))
        return Understanding(text, rewritten, topic, topic_kind, True, greeklish, f"pattern_{name}", deep)

    content = [w for w in words if normalize(w) not in _ARTICLES]
    plain = not any(normalize(w) in _QUESTION_WORDS for w in words)
    if 0 < len(content) <= MAX_BARE_WORDS and kind != "none" and plain:
        bare = " ".join(content)
        template = _BARE_NUTRIENT if kind == "nutrient" else _BARE_FOOD
        return Understanding(text, template.format(bare=bare), bare, kind, True, greeklish, f"bare_{kind}", deep)

    rewritten = text if greeklish or text != raw else None
    return Understanding(text, rewritten, None, kind, kind != "none", greeklish, "greeklish" if greeklish else "none",
                         deep)
