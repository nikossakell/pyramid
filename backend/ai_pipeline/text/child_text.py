"""
ai_pipeline/text/child_text.py — κείμενο που γράφει ένα παιδί: ΕΝΑΣ κανονικοποιητής για το λεξικό κινδύνου
(ai_pipeline/safety/risk_lexicon.py) και για την κατανόηση ερώτησης (ai_pipeline/rag/). Χωρίς μοντέλο.

    words(text) -> [Word]     οι λέξεις του κειμένου· Word.keys = όλα τα πιθανά φωνητικά κλειδιά της λέξης
    sound_key(normalized)     φωνητικό κλειδί: ό,τι ακούγεται ίδια γράφεται ίδια
    to_greek(text)            η πιο πιθανή ελληνική γραφή (για εμφάνιση στο μοντέλο, ποτέ για έλεγχο ασφάλειας)

Τι αντέχει:
  - κεφαλαία, τόνους, τελικό σίγμα, επαναλήψεις («θελωωω»), στίξη, emoji·
  - greeklish ανά ΛΕΞΗ, και μικτή γραφή μέσα στη λέξη («8έλω», «θeλω»). Τα αμφίσημα γράμματα δίνουν ΟΛΕΣ τις
    αναγνώσεις (x = χ/ξ, h = η/χ, u = ου/υ, 3 = ξ/ε, th = θ/τη), όχι μία μαντεψιά για όλο το μήνυμα·
  - ορθογραφικά: η ι υ ει οι υι → ι, ω → ο, αι → ε, διπλά σύμφωνα → μονά, αυ/ευ → αφ/αβ, εφ/εβ·
  - συντομογραφίες: δν, γτ, μ, κ, τπτ…

Το φωνητικό κλειδί είναι ΜΟΝΟ για σύγκριση. Καμία συνάρτηση εδώ δεν γράφει το κείμενο σε log ή αρχείο.
"""
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

LATIN = re.compile(r"[a-z]")
GREEK = re.compile(r"[α-ω]")
MAX_KEYS = 96                       # αναγνώσεις ανά λέξη
MAX_WORD_CHARS = 40
SENTENCE_END = "."                  # Word.surface ενός ορίου πρότασης (κανένα κλειδί)


def _norm(text: str) -> str:
    """Πεζά, χωρίς τόνους και διαλυτικά, τελικό σίγμα → σ (όπως το presentation.lexicon.normalize)."""
    t = unicodedata.normalize("NFKD", text)
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower().replace("ς", "σ")


# ---------------------------------------------------------------- φωνητικό κλειδί

_VOICELESS = "θκξπστφχψ"
_REPEAT = re.compile(r"([^\W\d])\1+")
_AF = re.compile(rf"([αε])[υβ](?=[{_VOICELESS}]|$)")
_AV = re.compile(r"([αε])υ")
_OU = "\x01"


@lru_cache(maxsize=20_000)
def _sound_word(w: str) -> str:
    w = w.replace("γγ", "γκ")
    w = _REPEAT.sub(r"\1", w).replace("ου", _OU)
    w = _AV.sub(r"\1β", _AF.sub(r"\1φ", w))
    for src, dst in (("ει", "ι"), ("οι", "ι"), ("υι", "ι"), ("αι", "ε"), ("η", "ι"), ("υ", "ι"), ("ω", "ο"),
                     ("κσ", "ξ"), ("πσ", "ψ")):
        w = w.replace(src, dst)
    return _REPEAT.sub(r"\1", w).replace(_OU, "ου")


def sound_key(normalized: str) -> str:
    """Το κλειδί κάθε λέξης ενός κανονικοποιημένου κειμένου (ό,τι δεν είναι λέξη μένει όπως είναι)."""
    return re.sub(r"\w+", lambda m: _sound_word(m.group(0)), normalized)


phonetic = sound_key                # παλιό όνομα


# ---------------------------------------------------------------- greeklish

# Κάθε θέση: (λατινικά, αναγνώσεις), η πιο συνηθισμένη πρώτη. Τα δίγραμμα δοκιμάζονται πριν από τα μονά.
_DIGRAPHS = {"th": ("θ",), "ch": ("χ",), "kh": ("χ",), "ps": ("ψ",), "ks": ("ξ",), "cs": ("ξ",), "ou": ("ου",),
             "oy": ("ου",), "au": ("αυ",), "eu": ("ευ",), "ph": ("πη", "φ")}
_SINGLE = {
    "a": ("α",), "b": ("β", "μπ"), "c": ("κ", "σ"), "d": ("δ", "ντ"), "e": ("ε",), "f": ("φ",), "g": ("γ", "γκ"),
    "h": ("η", "χ"), "i": ("ι",), "j": ("τζ", "ξ"), "k": ("κ",), "l": ("λ",), "m": ("μ",), "n": ("ν",), "o": ("ο",),
    "p": ("π",), "q": ("κ", "θ"), "r": ("ρ",), "s": ("σ",), "t": ("τ",), "u": ("ου", "υ"), "v": ("β", "ν"),
    "w": ("ω",), "x": ("χ", "ξ"), "y": ("υ",), "z": ("ζ",),
    "8": ("θ",), "9": ("θ",), "3": ("ξ", "ε"), "0": ("ο",), "4": ("ψ",),
}
_CONSONANT_OR_END = re.compile(r"$|[bcdfgklmnpqrstvxz]")
# Άρθρα: εδώ το th είναι σχεδόν πάντα τ + η («gia thn» = για την), όχι θ.
_ARTICLES = {"th": "τη", "thn": "την", "ths": "τησ", "sth": "στη", "sthn": "στην", "tn": "την", "tin": "την",
             "sthc": "στησ"}


def _readings(word: str) -> list[str]:
    """Οι ελληνικές αναγνώσεις μιας λέξης με λατινικά γράμματα (ή ψηφία ανάμεσα σε γράμματα), έως MAX_KEYS."""
    if word in _ARTICLES:
        return [_ARTICLES[word]]
    out = [""]
    i = 0
    while i < len(word):
        pair = word[i:i + 2]
        if pair in _DIGRAPHS:
            options, step = _DIGRAPHS[pair], 2
            if pair == "th" and _CONSONANT_OR_END.match(word[i + 2:]):
                options = ("θ", "τη")
        else:
            options, step = _SINGLE.get(word[i], (word[i],)), 1
        if len(out) * len(options) > MAX_KEYS:
            options = options[:1]
        out = [o + opt for opt in options for o in out]
        i += step
    return out


# ---------------------------------------------------------------- λέξεις

# Συντομογραφίες παιδιών, σε κανονικοποιημένα ελληνικά (και μετά τη μεταγραφή: «dn», «m»).
_ABBREV = {"δν": "δεν", "δεμ": "δεν", "γτ": "γιατι", "μ": "μου", "κ": "και", "κι": "και", "τπτ": "τιποτα", "σ": "σου",
           "θλ": "θελω", "θελ": "θελω", "μν": "μην", "κτ": "κατι", "πρπ": "πρεπει", "τπτα": "τιποτα",
           "τρ": "τωρα", "αλ": "αλλο", "κν": "κανω", "σχ": "σχολειο"}
_ELLIPSIS = re.compile(r"\.{2,}|…")
_TOKEN = re.compile(r"[^\W_]+|[.!?;\n;]")


@dataclass(frozen=True)
class Word:
    surface: str                    # κανονικοποιημένη γραφή του παιδιού (SENTENCE_END για όριο πρότασης)
    greek: str                      # η πιο πιθανή ελληνική γραφή, κανονικοποιημένη
    keys: frozenset[str]            # όλα τα πιθανά φωνητικά κλειδιά (και το λατινικό όπως γράφτηκε: «shake»)

    @property
    def is_break(self) -> bool:
        return self.surface == SENTENCE_END


BREAK = Word(SENTENCE_END, SENTENCE_END, frozenset())


@lru_cache(maxsize=20_000)
def _word(raw: str) -> Word:
    raw = raw[:MAX_WORD_CHARS]
    has_latin, has_greek = bool(LATIN.search(raw)), bool(GREEK.search(raw))
    if not has_latin and not (has_greek and re.search(r"\d", raw)):
        readings = [raw]
    else:
        readings = _readings(raw)
    keys = {sound_key(r) for r in readings}
    keys |= {sound_key(_ABBREV[r]) for r in readings if r in _ABBREV}
    if has_latin:
        keys.add(_REPEAT.sub(r"\1", raw))
    first = readings[0]
    return Word(raw, _ABBREV.get(first, first), frozenset(k for k in keys if k))


def words(text: str) -> list[Word]:
    """Οι λέξεις με τη σειρά τους· όριο πρότασης (. ! ; ? νέα γραμμή) = BREAK. Τα αποσιωπητικά δεν είναι όριο."""
    text = re.sub(r"(?i)\b([οό]),\s?(?=τι\b)", r"\1", text)           # «ό,τι» είναι μία λέξη
    out: list[Word] = []
    for tok in _TOKEN.findall(_norm(_ELLIPSIS.sub(" ", text or ""))):
        if tok[0] in ".!?;\n;":
            if out and not out[-1].is_break:
                out.append(BREAK)
        else:
            out.append(_word(tok))
    if out and out[-1].is_break:
        out.pop()
    return out


# ---------------------------------------------------------------- ολόκληρο κείμενο

def is_greeklish(text: str) -> bool:
    """Κυρίως λατινικά γράμματα και τουλάχιστον τρία (όχι μια σκέτη «βιταμίνη C»)."""
    low = _norm(text)
    latin, greek = len(LATIN.findall(low)), len(GREEK.findall(low))
    return latin >= 3 and latin > greek


_FINAL_S = re.compile(r"σ\b")


def to_greek(text: str) -> str:
    """Ελληνική μεταγραφή ενός κειμένου σε greeklish (η πιο συνηθισμένη ανάγνωση κάθε λέξης)· αλλιώς το ίδιο."""
    if not is_greeklish(text):
        return text
    low = _norm(text)
    return _FINAL_S.sub("ς", re.sub(r"[^\W_]*[a-z][^\W_]*", lambda m: _word(m.group(0)).greek, low))


def greek_variants(text: str) -> list[str]:
    """[μεταγραφή] για greeklish, αλλιώς []."""
    return [to_greek(text)] if is_greeklish(text) else []
