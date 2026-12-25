"""
rule_engine/card_rules.py — Layer 3b: το πακέτο της ημέρας για το Fridge Fight (docs/game/README.md).

Δεν προκύπτει από την EFSA. Είναι σχεδιαστική απόφαση· όλα εδώ είναι ΠΡΟΣΧΕΔΙΟ προς έγκριση.
Έκδοση 0.4 (2026-12-25): ένα πακέτο για κάθε ημέρα, με μία καινούρια κάρτα ή άδειο. Όσο περισσότερα γεύματα και όσο
περισσότερες ενθαρρυνόμενες ομάδες τροφίμων είχε η ημέρα, τόσο πιο πιθανό να έχει κάρτα. Δεν υπάρχουν διπλές κάρτες ούτε
επίπεδα: κάθε φαγητό έχει πάντα τις ίδιες ιδιότητες.

Αρχές ασφαλείας (δεν αλλάζουν χωρίς έγκριση παιδίατρου):
- Επιβράβευση μόνο για καταγραφή και για ποικιλία ομάδων τροφίμων που ενθαρρύνονται.
- ΠΟΤΕ για λιγότερο φαγητό, παράλειψη γεύματος, θερμίδες ή βάρος.
- ΚΑΜΙΑ ΤΙΜΩΡΙΑ: τίποτα δεν μειώνει την πιθανότητα και τίποτα δεν αφαιρείται. Οι ομάδες που δεν ενθαρρύνονται απλώς
  δεν προσθέτουν. Κενή ημέρα = άδειο πακέτο, δεν μηδενίζει τίποτα.
- Όρια (MAX_MEALS, MAX_GROUPS), ώστε να μην έχει νόημα να καταγράφει κανείς γεύματα που δεν έφαγε ή να τρώει παραπάνω.
- Δίχτυ: η πρώτη ημέρα καταγραφής δίνει πάντα κάρτα, και μετά από DRY_LIMIT άδεια πακέτα σε ημέρες με καταγραφή το
  επόμενο έχει πάντα κάρτα.
- Καμία σύγκριση με άλλα παιδιά, καμία αγορά, καμία ανταλλαγή.
"""
import hashlib
import random
from dataclasses import dataclass
from datetime import date
from typing import Collection

CARD_RULES_VERSION = "0.4"
PACK_RULE_ID = "PACK-01"

# ΠΡΟΣΧΕΔΙΟ: ομάδες που ενθαρρύνονται (κωδικοί από food_groups.csv, έγκριση διαιτολόγου)
ENCOURAGED_GROUPS = frozenset({"vegetables", "fruit", "legumes", "whole_grains", "dairy", "fish", "nuts"})
MAX_MEALS = 4
MAX_GROUPS = 5

# Οι κάρτες του παιχνιδιού, ίδιες με το frontend/src/game/data/cards.json (το ελέγχει test). Τα σύνολα ανοίγουν με τις
# ΣΥΝΟΛΙΚΕΣ ημέρες καταγραφής, όχι με συνεχόμενες.
STARTER_CARDS = ("yogurt", "olives", "feta")
CARD_SETS: tuple[tuple[str, ...], ...] = (
    ("chickpeas", "onion", "pomegranate", "tomato", "corn", "sardines", "pasta", "egg"),
    ("halloumi", "watermelon", "broccoli", "apple", "octopus", "orange", "mandarin", "chicken"),
    ("lentil-soup", "peas", "banana", "shrimp", "strawberries", "spinach", "salmon", "souvlaki"),
)
SET_OPENS_AT = (1, 8, 22)
FIRST_CARD = "chickpeas"            # το πρώτο πακέτο με καταγραφή: ίδια κάρτα για όλους, για να μάθουν το παιχνίδι
DRY_LIMIT = 5

# 24 κάρτες για 84 ημέρες: χαμηλές πιθανότητες, ώστε η συλλογή να μη γεμίζει νωρίς (scripts/simulate_packs.py)
BASE_CHANCE, MEAL_CHANCE, GROUP_CHANCE = 0.12, 0.04, 0.05
TOP_SET_BASE, TOP_SET_PER_GROUP = 0.30, 0.08


@dataclass(frozen=True)
class DayActivity:
    day: date
    confirmed_meals: int
    is_complete: bool
    food_groups: frozenset[str] = frozenset()   # ομάδες των επιβεβαιωμένων τροφίμων της ημέρας


@dataclass(frozen=True)
class Pack:
    day: date
    cards: tuple[str, ...]          # κενό: «Έλα πάλι αύριο»
    reason: str
    rule_id: str = PACK_RULE_ID
    rule_version: str = CARD_RULES_VERSION


def day_score(a: DayActivity) -> tuple[int, int]:
    """(γεύματα, ενθαρρυνόμενες ομάδες) που μετρούν για το πακέτο, με τα όριά τους."""
    return min(MAX_MEALS, max(0, a.confirmed_meals)), min(MAX_GROUPS, len(a.food_groups & ENCOURAGED_GROUPS))


def card_chance(meals: int, groups: int) -> float:
    """Πιθανότητα να έχει το πακέτο κάρτα."""
    return 0.0 if meals <= 0 else BASE_CHANCE + MEAL_CHANCE * (meals - 1) + GROUP_CHANCE * groups


def seeded_rng(participant_id: str, day: date) -> random.Random:
    """Ίδιο παιδί και ίδια ημέρα = ίδιο πακέτο, όσες φορές κι αν τρέξει η εργασία."""
    digest = hashlib.sha256(f"{CARD_RULES_VERSION}|{participant_id}|{day.isoformat()}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _pick(owned: Collection[str], logged_days: int, groups: int, rng: random.Random) -> str | None:
    """Μία κάρτα που το παιδί ΔΕΝ έχει. Οι ομάδες τροφίμων φέρνουν πιο συχνά την πιο νέα ομάδα καρτών."""
    left = [[c for c in s if c not in owned] for s, at in zip(CARD_SETS, SET_OPENS_AT) if logged_days >= at]
    if not any(left):
        return None                             # έχει όλες όσες έχουν ανοίξει ως τώρα
    p_top = 1.0 if len(left) == 1 else TOP_SET_BASE + TOP_SET_PER_GROUP * groups
    first = len(left) - 1 if rng.random() < p_top else rng.randrange(len(left) - 1)
    for i in [first] + [j for j in reversed(range(len(left))) if j != first]:
        if left[i]:
            return rng.choice(left[i])
    return None


def has_all(owned: Collection[str]) -> bool:
    """Γεμάτη συλλογή: δεν έρχονται άλλα πακέτα."""
    return all(c in owned for s in CARD_SETS for c in s)


def open_day_pack(today: DayActivity, logged_days: int, owned: Collection[str], dry_streak: int, rng: random.Random) -> Pack:
    """Το πακέτο της ημέρας: μία καινούρια κάρτα ή καμία. logged_days: συνολικές ημέρες με γεύμα έως και σήμερα. owned:
    κάρτες από προηγούμενα πακέτα. dry_streak: άδεια πακέτα στη σειρά, μόνο από ημέρες με καταγραφή."""
    meals, groups = day_score(today)
    note = f"meals={meals} groups={groups}"
    if meals == 0:
        return Pack(today.day, (), note)
    first_day = logged_days <= 1
    sure = first_day or dry_streak >= DRY_LIMIT
    if rng.random() >= card_chance(meals, groups) and not sure:
        return Pack(today.day, (), note)
    card = FIRST_CARD if first_day and FIRST_CARD not in owned else _pick(owned, logged_days, groups, rng)
    return Pack(today.day, (card,) if card else (), note + (" sure" if sure else ""))
