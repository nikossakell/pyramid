"""
ai_pipeline/text/child_text.py — κείμενο που γράφει ένα παιδί: greeklish και ορθογραφικά λάθη (Απόφαση 2026-12-17).

Ένα παιδί 10-16 ετών δεν γράφει πάντα σωστά ελληνικά. Δύο εργαλεία, χωρίς μοντέλο:

  greek_variants(text): αν το κείμενο είναι κυρίως λατινικοί χαρακτήρες (greeklish: «ti exoun oi fakes», «8elw»,
      «ksérasa»), οι πιθανές ελληνικές μεταγραφές του. Τα αμφίσημα γράμματα δίνουν παραλλαγές: x = χ ή ξ, h = η ή χ,
      u = ου ή υ. Η πρώτη παραλλαγή είναι η πιο συνηθισμένη (x = χ, h = η, u = ου). Ελληνικό κείμενο: κενή λίστα.

  phonetic(normalized): «φωνητικό κλειδί» ενός κανονικοποιημένου κειμένου (πεζά, χωρίς τόνους· presentation.lexicon
      .normalize): ό,τι ακούγεται ίδια γράφεται ίδια. ι = η = υ = ει = οι = υι, ο = ω, ε = αι, διπλά σύμφωνα → μονά.
      Έτσι «ξαίρασα», «εμμετός», «ανωρεξία», «βουλημία» δίνουν το ίδιο κλειδί με τη σωστή γραφή.

Χρήση: το λεξικό κινδύνου (ai_pipeline/safety/risk_lexicon.py) ελέγχει και τις μεταγραφές και, για τις κατηγορίες με
προτεραιότητα, και το φωνητικό κλειδί· ο Βοηθός (ai_pipeline/rag/query_understanding.py) ψάχνει με τη μεταγραφή.
"""
import re
from itertools import product

LATIN = re.compile(r"[a-z]")
GREEK = re.compile(r"[α-ωάέήίόύώϊϋΐΰ]")

# Δίγραμμα πρώτα (η σειρά μετράει). Μόνο ό,τι είναι σχεδόν πάντα το ίδιο.
_DIGRAPHS = (
    ("th", "θ"), ("ch", "χ"), ("kh", "χ"), ("ps", "ψ"), ("ks", "ξ"), ("cs", "ξ"),
    ("ou", "ου"), ("oy", "ου"), ("ei", "ει"), ("oi", "οι"), ("ai", "αι"),
    ("mp", "μπ"), ("nt", "ντ"), ("gk", "γκ"), ("gg", "γγ"),
)
_SINGLE = {
    "a": "α", "b": "β", "v": "β", "g": "γ", "d": "δ", "e": "ε", "z": "ζ", "i": "ι", "k": "κ", "c": "κ", "l": "λ",
    "m": "μ", "n": "ν", "o": "ο", "w": "ω", "p": "π", "r": "ρ", "s": "σ", "t": "τ", "y": "υ", "f": "φ", "j": "τζ",
    "q": "κ", "8": "θ", "3": "ξ", "0": "ο",
}
_AMBIGUOUS = {"x": ("χ", "ξ"), "h": ("η", "χ"), "u": ("ου", "υ")}
MAX_VARIANTS = 4


def is_greeklish(text: str) -> bool:
    """Κυρίως λατινικά γράμματα και τουλάχιστον τρία (όχι μια σκέτη «βιταμίνη C»)."""
    low = text.lower()
    latin, greek = len(LATIN.findall(low)), len(GREEK.findall(low))
    return latin >= 3 and latin > greek


def _strip_latin_accents(text: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", text)
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _transliterate(word: str, choice: dict[str, str]) -> str:
    out, i = [], 0
    while i < len(word):
        pair = word[i:i + 2]
        hit = next((g for lat, g in _DIGRAPHS if pair == lat), None)
        if hit:
            out.append(hit)
            i += 2
            continue
        c = word[i]
        out.append(choice[c] if c in choice else _SINGLE.get(c, c))
        i += 1
    return "".join(out)


def greek_variants(text: str) -> list[str]:
    """Ελληνικές μεταγραφές ενός κειμένου σε greeklish (η πιο πιθανή πρώτη)· [] αν δεν είναι greeklish."""
    if not is_greeklish(text):
        return []
    low = _strip_latin_accents(text.lower())
    present = [c for c in _AMBIGUOUS if c in low]
    variants: list[str] = []
    for picks in product(*(_AMBIGUOUS[c] for c in present)):
        choice = dict(zip(present, picks))
        v = re.sub(r"[a-z0-9]+", lambda m: _transliterate(m.group(0), choice) if LATIN.search(m.group(0)) else m.group(0),
                   low)
        v = re.sub(r"σ\b", "ς", v)
        if v not in variants:
            variants.append(v)
        if len(variants) >= MAX_VARIANTS:
            break
    return variants


_KEEP = (("ου", "\x01"), ("αυ", "\x02"), ("ευ", "\x03"))


def phonetic(normalized: str) -> str:
    """Φωνητικό κλειδί κανονικοποιημένου ελληνικού κειμένου (βλ. docstring του module)."""
    t = normalized
    for src, mark in _KEEP:
        t = t.replace(src, mark)
    for src, dst in (("ει", "ι"), ("οι", "ι"), ("υι", "ι"), ("αι", "ε"), ("η", "ι"), ("υ", "ι"), ("ω", "ο")):
        t = t.replace(src, dst)
    t = re.sub(r"([^\W\d])\1+", r"\1", t)
    for src, mark in _KEEP:
        t = t.replace(mark, src)
    return t
