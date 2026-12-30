"""
app/services/food_info.py — «τι έχει αυτό το φαγητό», σε λέξεις, για το αγαπημένο φαγητό του παιδιού (S03, S17) και το
GET /foods/{food_id}/about (Απόφαση 2026-12-17).

Ντετερμινιστικό, χωρίς μοντέλο: από τα θρεπτικά ανά 100 g του καταλόγου και τη μεσαία μερίδα, σε σύγκριση με τις τιμές
αναφοράς EFSA για 10-16 ετών (μέσος όρος αγοριών / κοριτσιών, PRI ή AI, αλλιώς AR). Ένα θρεπτικό «ξεχωρίζει» όταν μια
μεσαία μερίδα δίνει τουλάχιστον HIGHLIGHT_SHARE της ημερήσιας αναφοράς· η ενέργεια όταν δίνει ENERGY_SHARE.

Κανόνες του κειμένου:
  - R1: καμία ποσότητα, κανένας αριθμός, κανένα ποσοστό (ούτε «B12»: γράφεται «βιταμίνες της ομάδας Β»)·
  - μόνο θετικά: τι δίνει το φαγητό στο σώμα. Ποτέ «προτίμησε κάτι πιο υγιεινό», ποτέ νάτριο, ζάχαρη ή λίπος·
  - αν δεν ξεχωρίζει τίποτα, το κείμενο της ομάδας (display_food_groups.csv, offers_el).
Όλα τα όρια και τα κείμενα είναι ΠΡΟΣΧΕΔΙΟ [*έγκριση διαιτολόγου].
"""
from collections import defaultdict
from typing import Iterable, Optional

from rule_engine.models import DRVType, ReferenceValue

from ai_pipeline.text.child_language import BONES, unify_bones
from app.services.food_catalog import CatalogFood, DisplayGroup, FoodCatalog

AGE_RANGE = (10, 16)                  # πρωτόκολλο
REFERENCE_BODY_WEIGHT_KG = 45.0       # ΠΡΟΣΧΕΔΙΟ: για την πρωτεΐνη (EFSA: g / kg σωματικού βάρους)
HIGHLIGHT_SHARE = 0.15                # ΠΡΟΣΧΕΔΙΟ
ENERGY_SHARE = 0.10                   # ΠΡΟΣΧΕΔΙΟ
MAX_HIGHLIGHTS = 3

# nutrient_id -> (αιτιατική: «έχει …», ονομαστική με άρθρο, τι κάνει). Χωρίς νάτριο (ποτέ ως «καλό»).
NUTRIENT_WORDS: dict[str, tuple[str, str, str]] = {
    "protein": ("πρωτεΐνη", "Η πρωτεΐνη", "βοηθά τους μυς σου να δυναμώνουν"),
    "calcium": ("ασβέστιο", "Το ασβέστιο", f"κρατά γερά τα {BONES} και τα δόντια σου"),
    "iron": ("σίδηρο", "Ο σίδηρος", "βοηθά το αίμα να πηγαίνει οξυγόνο σε όλο σου το σώμα"),
    "fibre": ("φυτικές ίνες", "Οι φυτικές ίνες", "βοηθούν την κοιλιά σου να δουλεύει καλά"),
    "vitamin_c": ("βιταμίνη C", "Η βιταμίνη C", "βοηθά τον οργανισμό σου να αμύνεται"),
    "vitamin_a": ("βιταμίνη Α", "Η βιταμίνη Α", "βοηθά τα μάτια σου να βλέπουν καλά"),
    "vitamin_d": ("βιταμίνη D", "Η βιταμίνη D", unify_bones("βοηθά τα κόκαλά σου να μεγαλώνουν γερά")),
    "vitamin_b12": ("βιταμίνες της ομάδας Β", "Οι βιταμίνες της ομάδας Β", "βοηθούν το σώμα σου να παίρνει ενέργεια"),
    "folate": ("φυλλικό οξύ", "Το φυλλικό οξύ", "βοηθά το σώμα σου να φτιάχνει καινούργια κύτταρα"),
}
# Δεύτερο πρόσωπο («παίρνεις»): το όνομα του φαγητού είναι άλλοτε ενικός, άλλοτε πληθυντικός («Φακές»)
ENERGY_WORDS = "ενέργεια για παιχνίδι, άθληση και διάβασμα"
QUICK_ENERGY_WORDS = "παίρνεις γρήγορη ενέργεια και η παρέα γίνεται πιο νόστιμη!"


def daily_references(references: Iterable[ReferenceValue]) -> dict[str, float]:
    """nutrient_id -> μία ημερήσια τιμή αναφοράς για 10-16 ετών (στη μονάδα του καταλόγου ανά ημέρα)."""
    by: dict[tuple[str, DRVType], list[float]] = defaultdict(list)
    lo, hi = AGE_RANGE
    for r in references:
        if r.value is None or r.age_max_y < lo or r.age_min_y > hi:
            continue
        value = r.value * REFERENCE_BODY_WEIGHT_KG if "/kg" in r.unit else r.value
        by[(r.nutrient_id, r.drv_type)].append(value)
    out: dict[str, float] = {}
    for nutrient in {n for n, _ in by}:
        for kind in (DRVType.PRI, DRVType.AI, DRVType.AR):
            values = by.get((nutrient, kind))
            if values:
                out[nutrient] = sum(values) / len(values)
                break
    return out


def _join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} και {words[-1]}"


def highlights(food: CatalogFood, refs: dict[str, float]) -> tuple[bool, list[str]]:
    """(δίνει πολλή ενέργεια, θρεπτικά που ξεχωρίζουν με σειρά μεριδίου)· μόνο τα θετικά του NUTRIENT_WORDS."""
    grams = food.portions_g.get("medium", 0.0)
    per_100 = food.item.nutrients_per_100g
    share = lambda n: per_100[n] * grams / 100 / refs[n] if n in per_100 and refs.get(n) else 0.0   # noqa: E731
    ranked = sorted((n for n in NUTRIENT_WORDS if share(n) >= HIGHLIGHT_SHARE), key=share, reverse=True)
    return share("energy") >= ENERGY_SHARE, ranked[:MAX_HIGHLIGHTS]


def about_food(food: CatalogFood, group: Optional[DisplayGroup], refs: dict[str, float]) -> str:
    """Δύο σύντομες προτάσεις για το παιδί, χωρίς αριθμούς. Π.χ. «Παστίτσιο: παίρνεις ενέργεια …, αλλά και πρωτεΐνη.»"""
    energy, nutrients = highlights(food, refs)
    parts = [ENERGY_WORDS] if energy else []
    if nutrients:
        parts.append(f"{_join([NUTRIENT_WORDS[n][0] for n in nutrients])}")
    if not parts:
        # Ομάδες «που είχες» (shown): το κείμενο της ομάδας. Οι άλλες (γλυκά, αλμυρά σνακ…) έχουν κείμενα που μιλούν και
        # για «λίγο», που δεν ταιριάζει στο αγαπημένο φαγητό του παιδιού: ένα σταθερό θετικό κείμενο.
        if group is not None and group.shown and group.offers_el:
            return f"{food.name_el} ({group.label_el}): {group.offers_el}"
        return f"{food.name_el}: {QUICK_ENERGY_WORDS}"
    first = f"{food.name_el}: παίρνεις {', αλλά και '.join(parts)}."
    if not nutrients:
        return first
    why = [f"{NUTRIENT_WORDS[n][1]} {NUTRIENT_WORDS[n][2]}" for n in nutrients[:2]]
    second = why[0] if len(why) == 1 else f"{why[0]} και {why[1][0].lower()}{why[1][1:]}"
    return f"{first} {second}."


def food_about(catalog: FoodCatalog, food_id: str, references: Iterable[ReferenceValue]) -> Optional[dict]:
    """{food_id, name_el, food_group, about_el} ή None αν το τρόφιμο δεν είναι στον κατάλογο."""
    food = catalog.get(food_id)
    if food is None:
        return None
    text = about_food(food, catalog.display_group(food.food_group), daily_references(references))
    return {"food_id": food.food_id, "name_el": food.name_el, "food_group": food.food_group, "about_el": text}
