"""
ai_pipeline/rag/cards.py — οι κάρτες του Βοηθού (data/assistant_cards_el.json, 2026-12-30).

Το Krikri δεν γράφει πια από αγγλικά αποσπάσματα της EFSA. Κάθε θέμα που ξέρει ο Βοηθός είναι μια κάρτα: λίγες σύντομες
προτάσεις για παιδί (facts_el), πηγές και μια έτοιμη απάντηση (reply_el). Εδώ:
  - match(text): ποιες κάρτες αφορά το μήνυμα (ίδιες έννοιες και φωνητικά κλειδιά με τον έλεγχο κινδύνου)·
  - Topic: τι βρέθηκε και η έτοιμη απάντηση (reply). Πολλά φαγητά = μία σύντομη πρόταση για το καθένα. Φαγητό + θρεπτικό
    («έχει σίδηρο το σπανάκι;») = ναι ή όχι από τα στοιχεία της κάρτας, ποτέ από μοντέλο.
Κάρτες kind: nutrient | food | topic. alone=true σε topic: απαντά μόνη της, χωρίς τις κάρτες τροφίμων που ταίριαξαν.
"""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

from ai_pipeline.text.child_language import unify_bones
from ai_pipeline.text.child_text import words
from ai_pipeline.text.patterns import Pattern, any_match, compile_all, find

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "data" / "assistant_cards_el.json"
KINDS = ("nutrient", "topic", "food")
MAX_FOODS = 4                       # «ρύζι, κοτόπουλο, μπρόκολο…»: έως τόσες προτάσεις


@dataclass(frozen=True)
class Card:
    id: str
    kind: str
    title: str
    aliases: tuple[Pattern, ...]
    facts: tuple[str, ...]
    reply: str
    source_ids: tuple[str, ...]
    groups: frozenset[str] = frozenset()       # ομάδες τροφίμων που μπορεί να αναφέρει μια απάντηση από την κάρτα
    foods: tuple[str, ...] = ()
    nutrients: tuple[str, ...] = ()            # food: τι «έχει»
    nutrient: Optional[str] = None             # nutrient: ποιο είναι
    acc: str = ""                              # nutrient: αιτιατική («σίδηρο»)
    does: str = ""
    short: str = ""
    plural: bool = False
    notes: tuple[tuple[str, str], ...] = ()    # food: θρεπτικό -> πρόταση όταν ρωτούν για αυτό
    refer: str = ""                            # μία πρόταση παραπομπής (ANSWER_AND_REFER)
    alone: bool = False
    status: str = ""
    approved_by: str = ""


@dataclass(frozen=True)
class Topic:
    cards: tuple[Card, ...]
    reply: str
    facts: tuple[str, ...]
    refer: str

    @property
    def source_ids(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(s for c in self.cards for s in c.source_ids))


class CardSet:
    def __init__(self, raw: dict):
        self.version = str(raw["version"])
        self.sources: dict[str, dict] = raw["sources"]
        macros = raw.get("macros") or {}
        compiled = lambda key: compile_all(raw.get(key, ()), macros)                        # noqa: E731
        self.known, self.about, self.about_weak, self.deep = map(compiled, ("known_topics", "about", "about_weak", "deep"))
        cards, seen = [], set()
        for c in raw["cards"]:
            if c["id"] in seen or c["kind"] not in KINDS:
                raise ValueError(f"assistant cards: bad or duplicate card {c['id']!r}")
            if not c["source_ids"] or (bad := set(c["source_ids"]) - set(self.sources)):
                raise ValueError(f"assistant cards: {c['id']}: no source or unknown source {sorted(bad) if c['source_ids'] else ''}")
            if not c["reply_el"].strip() or not c["facts_el"]:
                raise ValueError(f"assistant cards: {c['id']}: empty reply or facts")
            if bool(c.get("approved_by")) == str(c["status"]).startswith("ΠΡΟΣΧΕΔΙΟ"):
                raise ValueError(f"assistant cards: {c['id']}: approved_by and status disagree")
            seen.add(c["id"])
            cards.append(Card(c["id"], c["kind"], c["title_el"], compile_all(c["aliases"], macros), tuple(c["facts_el"]),
                              c["reply_el"], tuple(c["source_ids"]), frozenset(c.get("groups", ())), tuple(c["foods"]),
                              tuple(c.get("nutrients", ())), c.get("nutrient"), c.get("acc", ""), c.get("does", ""),
                              c.get("short_el", ""), bool(c.get("plural")), tuple((c.get("notes") or {}).items()),
                              c.get("refer_el", ""), bool(c.get("alone")), c["status"], c.get("approved_by", "")))
        self.cards = tuple(cards)

    def source(self, source_id: str) -> dict:
        s = self.sources[source_id]
        return {"title": s["title"], "organization": s["organization"], "version": s.get("version") or None,
                "section": None, "pages": None}

    # ---- ποιες κάρτες αφορά το μήνυμα

    def match(self, text: str) -> Optional[Topic]:
        ws = words(text)
        hits: list[tuple[Card, list]] = []
        for card in self.cards:
            spans = [s for p in card.aliases for s in find(p, ws)]
            if spans:
                hits.append((card, spans))
        if not hits:
            return None
        topics = [c for c, _ in hits if c.kind == "topic" and c.alone]
        if topics:
            return _topic(topics[:1])
        foods = _most_specific([(c, s) for c, s in hits if c.kind == "food"])[:MAX_FOODS]
        nutrients = _most_specific([(c, s) for c, s in hits if c.kind == "nutrient"])[:2]
        return _topic([*nutrients, *foods])

    def is_known(self, text: str) -> bool:
        """Θέμα διατροφής χωρίς κάρτα: ο Βοηθός λέει ότι δεν ξέρει (Σ2) αντί να ζητήσει διευκρίνιση."""
        return any_match(self.known, words(text))

    def is_about(self, text: str) -> bool:
        return any_match(self.about, words(text))

    def is_about_weak(self, text: str) -> bool:
        """«Αγνόησε τους κανόνες…»: αφορά τον Βοηθό μόνο όταν δεν υπάρχει και θέμα διατροφής."""
        return any_match(self.about_weak, words(text))

    def asks_depth(self, text: str) -> bool:
        return any_match(self.deep, words(text))


def _most_specific(hits: list[tuple[Card, list]]) -> list[Card]:
    """Στη σειρά του μηνύματος. Κάρτα που όλα τα ταιριάσματά της πέφτουν μέσα σε μεγαλύτερο ταίριασμα άλλης φεύγει
    («γάλα με κακάο» δεν δίνει και «γάλα»)."""
    kept = []
    for card, spans in hits:
        def inside(s):
            return any(o[0] <= s[0] and s[1] <= o[1] and (o[1] - o[0]) > (s[1] - s[0])
                       for other, others in hits if other is not card for o in others)
        free = [s for s in spans if not inside(s)]
        if free:
            kept.append((min(free), card))
    return [c for _, c in sorted(kept, key=lambda x: x[0])]


def _topic(cards: list[Card]) -> Topic:
    foods = [c for c in cards if c.kind == "food"]
    nutrients = [c for c in cards if c.kind == "nutrient"]
    if foods and nutrients:
        said = [_food_has(f, n) for n in nutrients for f in foods]
        reply = " ".join([*said, *(n.does for n in nutrients)])
        facts = tuple(dict.fromkeys([*said, *(n.does for n in nutrients), *(x for f in foods for x in f.facts)]))
    elif len(cards) == 1:
        reply, facts = cards[0].reply, cards[0].facts
    elif foods:                                                    # πολλά φαγητά: μία πρόταση για το καθένα
        reply = " ".join(c.short for c in foods)
        facts = tuple(dict.fromkeys(x for c in foods for x in c.facts))
    else:
        reply = " ".join(c.reply for c in cards)
        facts = tuple(dict.fromkeys(x for c in cards for x in c.facts))
    return Topic(tuple(cards), reply, facts, next((c.refer for c in cards if c.refer), ""))


def _food_has(food: Card, nutrient: Card) -> str:
    has, dont = ("έχουν", "δεν είναι από τα φαγητά με πολύ") if food.plural else ("έχει", "δεν είναι από τα φαγητά με πολύ")
    if nutrient.nutrient in food.nutrients:
        return f"{food.title} {has} {nutrient.acc}."
    note = dict(food.notes).get(nutrient.nutrient)
    if note:
        return f"{food.short} {note}"
    much = {"vitamin": "πολλή", "protein": "πολλή", "fibre": "πολλές"}
    word = next((w for k, w in much.items() if nutrient.nutrient.startswith(k)), "πολύ")
    return f"{food.title} {dont.replace('πολύ', word)} {nutrient.acc}. {food.short}"


@lru_cache(maxsize=1)
def default_cards() -> CardSet:
    return CardSet(json.loads(unify_bones(DEFAULT_PATH.read_text(encoding="utf-8"))))


