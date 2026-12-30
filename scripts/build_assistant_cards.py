#!/usr/bin/env python3
"""
scripts/build_assistant_cards.py — φτιάχνει τις κάρτες ΤΡΟΦΙΜΩΝ του Βοηθού από τον πίνακα τροφίμων, χωρίς μοντέλο.

    python scripts/build_assistant_cards.py            # γράφει data/assistant_cards_el.json και docs/assistant_cards_review.md
    python scripts/build_assistant_cards.py --check    # σφάλμα αν τα αρχεία δεν είναι ενημερωμένα (το τρέχει και το pytest)

Οι κάρτες θρεπτικών και καθημερινών θεμάτων γράφονται με το χέρι μέσα στο data/assistant_cards_el.json και μένουν όπως
είναι. Οι κάρτες τροφίμων (kind=food) ξαναγράφονται ολόκληρες από το data/assistant_foods_el.csv.

«Το φαγητό έχει Χ» γράφεται ΜΟΝΟ με δύο κλειδιά:
  1. Όριο: Κανονισμός (ΕΕ) 1169/2011, Παράρτημα XIII: «σημαντική ποσότητα» = 15% της τιμής αναφοράς ανά 100 g (7,5% ανά
     100 ml στα ποτά). Κανονισμός (ΕΚ) 1924/2006, Παράρτημα: «πηγή φυτικών ινών» = 3 g ανά 100 g ή 1,5 g ανά 100 kcal·
     «πηγή πρωτεϊνών» = 12% της ενέργειας. Με τις τιμές του data/food_nutrients.csv· τιμή που λείπει = δεν το φτάνει.
     Σε οικογένεια τροφίμων (π.χ. «τυρί») πρέπει να το φτάνουν τουλάχιστον τα δύο τρίτα.
  2. Η γνώμη της EFSA για το θρεπτικό ονομάζει την ομάδα του τροφίμου ως πηγή (EFSA_GROUPS, με το απόσπασμα).
Έως MAX_NUTRIENTS, όσα ξεπερνούν περισσότερο το όριο. Στο παιδί κανένας αριθμός.
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CARDS, FOODS = DATA / "assistant_cards_el.json", DATA / "assistant_foods_el.csv"
REVIEW = ROOT / "docs" / "assistant_cards_review.md"

NRV = {"vitamin_a": 800, "vitamin_d": 5, "vitamin_c": 80, "folate": 200, "vitamin_b12": 2.5, "calcium": 800, "iron": 14}
SHARE, SHARE_DRINK = 0.15, 0.075
FIBRE_PER_100G, FIBRE_PER_100KCAL, PROTEIN_ENERGY = 3.0, 1.5, 0.12
KJ_PER_KCAL, KJ_PER_G_PROTEIN = 4.184, 17.0
DRINKS = {"milk_whole", "milk_semi", "chocolate_milk", "orange_juice"}
FAMILY_SHARE = 2 / 3
MAX_NUTRIENTS = 4
ORDER = ("iron", "calcium", "fibre", "protein", "folate", "vitamin_c", "vitamin_a", "vitamin_d", "vitamin_b12")
# Ποιες ομάδες ονομάζει ως πηγές η γνώμη της EFSA (chunk του ευρετηρίου, σελίδα)
EFSA_GROUPS = {
    "iron": ({"meat", "fish", "whole_grains", "legumes", "nuts", "eggs", "potatoes"}, "efsa_iron_2015:0005, σ. 2"),
    "calcium": ({"dairy", "vegetables", "legumes", "nuts", "fish"}, "efsa_calcium_2015:0007, σ. 2"),
    "fibre": ({"whole_grains", "legumes", "fruit", "vegetables", "potatoes"}, "efsa_fibre_2010:0006, σ. 2"),
    "protein": ({"meat", "fish", "eggs", "dairy", "whole_grains", "refined_grains", "legumes", "nuts"},
                "efsa_protein_2012:0006, σ. 2"),
    "folate": ({"vegetables", "legumes", "fruit", "nuts"}, "efsa_folate_2014:0077, σ. 21"),
    "vitamin_c": ({"fruit", "vegetables", "potatoes"}, "efsa_vitamin_c_2013:0067, σ. 19"),
    "vitamin_a": ({"dairy", "eggs", "vegetables", "fruit"}, "efsa_vitamin_a_2015:0012, σ. 3"),
    "vitamin_d": ({"fish", "eggs", "meat"}, "efsa_vitamin_d_2016:0083, σ. 20"),
    "vitamin_b12": ({"meat", "fish", "dairy", "eggs"}, "efsa_vitamin_b12_2015:0087, σ. 23"),
}
EFSA_SOURCE = {n: ref.split(":")[0] for n, (_, ref) in EFSA_GROUPS.items()}
ENERGY_GROUPS = {"refined_grains", "whole_grains", "potatoes"}       # nidirect_activity: πλούσιες σε υδατάνθρακες
BASE_SOURCES = ["food_table", "eu_1169_2011", "eu_1924_2006"]


def load_table() -> tuple[dict[str, dict[str, float]], dict[str, str]]:
    table: dict[str, dict[str, float]] = defaultdict(dict)
    with (DATA / "food_nutrients.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["amount_per_100g"].strip():
                table[r["food_id"]][r["nutrient_code"]] = float(r["amount_per_100g"])
    with (DATA / "foods.csv").open(encoding="utf-8", newline="") as f:
        groups = {r["food_id"]: r["food_group"] for r in csv.DictReader(f)}
    return table, groups


def times_threshold(food_id: str, nutrient: str, table) -> float:
    """Πόσες φορές το όριο του κανονισμού· 0 αν λείπει η τιμή. ≥ 1 = «έχει»."""
    row = table[food_id]
    x, energy_kj = row.get(nutrient), row.get("energy", 0.0) * 1000
    if x is None:
        return 0.0
    if nutrient in NRV:
        return x / (NRV[nutrient] * (SHARE_DRINK if food_id in DRINKS else SHARE))
    if nutrient == "fibre":
        per_kcal = x / (energy_kj / KJ_PER_KCAL / 100) / FIBRE_PER_100KCAL if energy_kj else 0.0
        return max(x / FIBRE_PER_100G, per_kcal)
    return x * KJ_PER_G_PROTEIN / energy_kj / PROTEIN_ENERGY if energy_kj else 0.0


def contained(food_ids: list[str], food_groups: set[str], table) -> list[str]:
    found = {}
    for n in ORDER:
        if not EFSA_GROUPS[n][0] & food_groups:
            continue
        times = [times_threshold(f, n, table) for f in food_ids]
        passing = [t for t in times if t >= 1]
        if len(passing) >= FAMILY_SHARE * len(times):
            found[n] = sum(passing) / len(passing)
    top = sorted(found, key=found.get, reverse=True)[:MAX_NUTRIENTS]
    return [n for n in ORDER if n in top]


def join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} και {words[-1]}"


def food_card(row: dict, nutrients: dict[str, dict], table, groups) -> dict:
    ids = row["food_ids"].split(";")
    if missing := [i for i in ids if i not in groups]:
        raise ValueError(f"{row['id']}: unknown food_id {missing}")
    own = {groups[i] for i in ids}
    all_groups = own | set(filter(None, row["extra_groups"].split(";")))
    has = contained(ids, all_groups, table)
    name, plural = row["name_el"], row["number"] == "pl"
    verb, gives = ("έχουν", "δίνουν") if plural else ("έχει", "δίνει")
    energy = bool(all_groups & ENERGY_GROUPS)
    sources = list(BASE_SOURCES)
    if has:
        head = f"{name} {verb} {join([nutrients[n]['acc'] for n in has])}."
        short = head
        facts = [head]
        if energy:
            facts.append(f"{name} σού {gives} ενέργεια για παιχνίδι και διάβασμα.")
        facts += [nutrients[n]["does"] for n in has[:3 if not energy else 2]]
        sources += list(dict.fromkeys(EFSA_SOURCE[n] for n in has)) + ["eu_432_2012"]
    elif energy:
        short = f"{name} σού {gives} ενέργεια για παιχνίδι και διάβασμα."
        facts = [short, "Αν βάλεις μαζί κάτι με πρωτεΐνη και λαχανικά, το πιάτο έχει περισσότερα θρεπτικά."]
    else:
        short = f"{name} {'είναι φρούτα' if plural else 'είναι φρούτο'}."
        if own != {"fruit"}:
            raise ValueError(f"{row['id']}: nothing to say")
        facts = [short, "Κάθε φρούτο δίνει κάτι διαφορετικό, γι' αυτό αξίζει να τρως διάφορα."]
        sources = ["food_table", "fao_greece"]
    if energy:
        sources.append("nidirect_activity")
    notes = dict(x.split("=", 1) for x in filter(None, row["note"].split("|")))
    reply = facts[:3 if not energy else 4]
    return {"id": f"food_{row['id']}", "kind": "food", "title_el": name, "plural": plural,
            "aliases": row["aliases"].split(";"), "facts_el": facts + list(notes.values()), "foods": ids,
            "groups": sorted(all_groups), "nutrients": has, "notes": notes, "short_el": short,
            "source_ids": list(dict.fromkeys(sources)), "reply_el": " ".join(reply),
            "status": "ΠΡΟΣΧΕΔΙΟ", "approved_by": ""}


def build(doc: dict) -> dict:
    table, groups = load_table()
    hand = [c for c in doc["cards"] if c["kind"] != "food"]
    nutrients = {c["nutrient"]: c for c in hand if c["kind"] == "nutrient"}
    with FOODS.open(encoding="utf-8", newline="") as f:
        food = [food_card(r, nutrients, table, groups) for r in csv.DictReader(f)]
    old = {c["id"]: c for c in doc["cards"]}
    for c in food:                                      # μια έγκριση μένει μόνο αν το περιεχόμενο δεν άλλαξε
        prev = old.get(c["id"])
        if prev and prev.get("approved_by") and all(prev.get(k) == c[k] for k in ("facts_el", "short_el", "reply_el")):
            c["status"], c["approved_by"] = prev["status"], prev["approved_by"]
    return {**doc, "cards": hand + food}


def review(doc: dict) -> str:
    kinds = (("nutrient", "Θρεπτικά"), ("topic", "Καθημερινά θέματα"), ("food", "Τρόφιμα"))
    src = doc["sources"]
    out = ["# Κάρτες του Βοηθού προς έλεγχο", "",
           "**Όλα τα κείμενα είναι ΠΡΟΣΧΕΔΙΟ.** Το παιδί βλέπει την έτοιμη απάντηση, ή μια απάντηση του Krikri που γράφτηκε "
           "μόνο από τα στοιχεία της κάρτας.", "",
           "Αρχείο που φτιάχνεται από το `scripts/build_assistant_cards.py`. Οι διορθώσεις γίνονται στο "
           "`data/assistant_cards_el.json` (θρεπτικά, θέματα) ή στο `data/assistant_foods_el.csv` (τρόφιμα).", "",
           "## Πότε γράφουμε ότι ένα φαγητό «έχει» ένα θρεπτικό", "",
           "Πρέπει να ισχύουν και τα δύο:", "",
           "1. Φτάνει το όριο της Ευρωπαϊκής Ένωσης, με τις τιμές του πίνακα τροφίμων μας: 15% της τιμής αναφοράς ανά 100 g "
           "(7,5% στα ποτά) για βιταμίνες και μέταλλα [Κανονισμός 1169/2011], 3 g ανά 100 g ή 1,5 g ανά 100 kcal για φυτικές "
           "ίνες και 12% της ενέργειας για πρωτεΐνη [Κανονισμός 1924/2006]. Σε οικογένεια τροφίμων, τουλάχιστον τα δύο τρίτα.",
           "2. Η γνώμη της EFSA για το θρεπτικό ονομάζει αυτή την ομάδα τροφίμων ως πηγή.", ""]
    for kind, title in kinds:
        cards = [c for c in doc["cards"] if c["kind"] == kind]
        out += [f"## {title} ({len(cards)})", ""]
        for c in cards:
            out += [f"### {c['title_el']}", "", f"**Έτοιμη απάντηση:** {c['reply_el']}", ""]
            if c.get("refer_el"):
                out += [f"**Παραπομπή στο τέλος:** {c['refer_el']}", ""]
            extra = [f for f in c["facts_el"] if f not in c["reply_el"]]
            if extra:
                out += ["Άλλα στοιχεία που μπορεί να χρησιμοποιήσει το Krikri:", *[f"- {f}" for f in extra], ""]
            out += [f"Πηγές: {'; '.join(src[s]['short'] for s in c['source_ids'])}. "
                    f"Κατάσταση: {c['status']}. Έγκριση: {c['approved_by'] or '—'}", ""]
    out += ["## Πηγές", ""] + [f"- **{v['short']}**: {v['title']}. {v['url']}" + (f" ({v['note']})" if v.get("note") else "")
                                for v in src.values()]
    return "\n".join(out) + "\n"


def render() -> tuple[str, str]:
    doc = build(json.loads(CARDS.read_text(encoding="utf-8")))
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n", review(doc)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    cards, md = render()
    if a.check:
        stale = [p.name for p, t in ((CARDS, cards), (REVIEW, md)) if not p.is_file() or p.read_text(encoding="utf-8") != t]
        print("stale: " + ", ".join(stale) if stale else "up to date")
        return 1 if stale else 0
    CARDS.write_text(cards, encoding="utf-8")
    REVIEW.write_text(md, encoding="utf-8")
    print(f"{cards.count(chr(34) + 'reply_el' + chr(34))} cards → {CARDS.relative_to(ROOT)}, {REVIEW.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
