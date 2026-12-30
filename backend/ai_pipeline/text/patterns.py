"""
ai_pipeline/text/patterns.py — «έννοιες» πάνω στα φωνητικά κλειδιά του child_text: λίγες λέξεις με μικρά κενά, όχι
ολόκληρες προτάσεις. Γράφονται σε απλά ελληνικά μέσα στα JSON (data/risk_lexicon.json, data/assistant_routes.json).

    θελω ~2 πεθαν*            «θέλω», έως 2 άλλες λέξεις, λέξη που αρχίζει από «πεθαν»
    κοβω|κοβομαι              εναλλακτικές
    {ΘΕΛΩ}                    μακροεντολή του αρχείου (λίστα εναλλακτικών)
    =δοση                     ακριβής γραφή, χωρίς φωνητικό κλειδί (το «δώσει» ακούγεται ίδια)
    #                         αριθμός
    $                         τέλος πρότασης ή μηνύματος

Τα κενά δεν περνούν όριο πρότασης. Λέξεις ≥ FUZZY_MIN γραμμάτων ανέχονται και ένα λάθος πλήκτρο (ένα γράμμα παραπάνω,
λιγότερο, άλλο ή αντιμετάθεση), ποτέ στο πρώτο γράμμα, και σε ολόκληρη λέξη ποτέ στο τελευταίο (εκεί είναι το πρόσωπο).
"""
import re
from dataclasses import dataclass
from typing import Iterable, Optional

from .child_text import Word, _norm, sound_key

FUZZY_MIN = 7
SUBST_MIN = 9                       # αλλαγή γράμματος μόνο σε μεγάλες λέξεις (Κυριακή ≠ κοιλιακοί)
_GAP = re.compile(r"~(\d+)")


@dataclass(frozen=True)
class Alt:
    key: str
    prefix: bool = False
    literal: bool = False

    def matches(self, w: Word) -> bool:
        if w.is_break:
            return False
        if self.literal:
            return self.key in (w.surface, w.greek)
        if self.prefix:
            return any(k.startswith(self.key) for k in w.keys) or (
                len(self.key) >= FUZZY_MIN and any(_close_prefix(k, self.key) for k in w.keys))
        return self.key in w.keys or (len(self.key) >= FUZZY_MIN and any(_close_word(k, self.key) for k in w.keys))


@dataclass(frozen=True)
class Slot:
    alts: tuple[Alt, ...]
    gap: int = 0                    # πόσες άλλες λέξεις επιτρέπονται πριν
    number: bool = False
    end: bool = False


@dataclass(frozen=True)
class Pattern:
    source: str
    slots: tuple[Slot, ...]


def _one_edit(a: str, b: str) -> bool:
    """Απόσταση ≤ 1 (παρεμβολή, διαγραφή, αλλαγή, αντιμετάθεση γειτονικών)."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return (len(a) >= SUBST_MIN and a[i + 1:] == b[i + 1:]) or (a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:])
    long, short = (a, b) if len(a) > len(b) else (b, a)
    return long[i + 1:] == short[i:]


def _close_prefix(key: str, stem: str) -> bool:
    return key[:1] == stem[0] and any(_one_edit(key[:n], stem) for n in (len(stem) - 1, len(stem), len(stem) + 1)
                                      if n <= len(key))


def _close_word(key: str, word: str) -> bool:
    return key[:1] == word[0] and key[-1:] == word[-1] and _one_edit(key, word)


def compile_pattern(source: str, macros: Optional[dict[str, str]] = None) -> Pattern:
    text = source
    for name, alts in (macros or {}).items():
        text = text.replace("{" + name + "}", alts)
    if "{" in text or "}" in text:
        raise ValueError(f"pattern {source!r}: unknown macro")
    slots, gap = [], 0
    for part in text.split():
        m = _GAP.fullmatch(part)
        if m:
            gap = int(m.group(1))
            continue
        if part == "#":
            slots.append(Slot((), gap, number=True))
        elif part == "$":
            slots.append(Slot((), gap, end=True))
        else:
            alts = []
            for a in part.split("|"):
                literal, prefix = a.startswith("="), a.endswith("*")
                body = a.lstrip("=").rstrip("*")
                if not body or _norm(body) != body or not re.fullmatch(r"\w+", body):
                    raise ValueError(f"pattern {source!r}: bad word {a!r} (lower case, no accents)")
                keys = {body} if literal else {sound_key(body)}
                if prefix and not literal and body[-2:] in ("αυ", "ευ"):       # νηστευ-: νηστεύω (β) και νήστευσα (φ)
                    keys |= {sound_key(body[:-1] + "β" + "α")[:-1]}
                alts += [Alt(k, prefix, literal) for k in sorted(keys)]
            slots.append(Slot(tuple(dict.fromkeys(alts)), gap))
        gap = 0
    if not slots or gap or slots[0].end:
        raise ValueError(f"pattern {source!r}: empty, or ends in a gap")
    return Pattern(source, tuple(slots))


def compile_all(sources: Iterable[str], macros: Optional[dict[str, str]] = None) -> tuple[Pattern, ...]:
    return tuple(compile_pattern(s, macros) for s in sources)


def _match_at(slots: tuple[Slot, ...], ws: list[Word], i: int, n: int) -> Optional[int]:
    """Τέλος του ταιριάσματος (δείκτης μετά την τελευταία λέξη) των slots[n:] από τη θέση i, αλλιώς None."""
    if n == len(slots):
        return i
    slot = slots[n]
    for skip in range(slot.gap + 1):
        j = i + skip
        if any(w.is_break for w in ws[i:j]):
            return None
        if slot.end:
            if j >= len(ws) or ws[j].is_break:
                return j
            continue
        if j >= len(ws) or ws[j].is_break:
            return None
        if (ws[j].surface.isdigit() if slot.number else any(a.matches(ws[j]) for a in slot.alts)):
            end = _match_at(slots, ws, j + 1, n + 1)
            if end is not None:
                return end
    return None


def find(pattern: Pattern, ws: list[Word]) -> list[tuple[int, int]]:
    """Όλα τα ταιριάσματα ως (αρχή, τέλος) σε λέξεις."""
    out = []
    for i in range(len(ws)):
        end = _match_at(pattern.slots, ws, i, 0)
        if end is not None:
            out.append((i, end))
    return out


def any_match(patterns: Iterable[Pattern], ws: list[Word]) -> bool:
    return any(find(p, ws) for p in patterns)


def unguarded(pattern: Pattern, guards: Iterable[Pattern], ws: list[Word]) -> bool:
    """True αν υπάρχει ταίριασμα που δεν το καλύπτει (ούτε εν μέρει) κάποιο αντιπαράδειγμα."""
    spans = find(pattern, ws)
    if not spans:
        return False
    covered = [s for g in guards for s in find(g, ws)]
    return any(not any(a < d and c < b for c, d in covered) for a, b in spans)
