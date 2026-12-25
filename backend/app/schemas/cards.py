"""app/schemas/cards.py — πακέτα καρτών του παιδιού και κατάσταση του Fridge Fight.

PackOut: ένα πακέτο ανά ημέρα. `cards` = κωδικός της κάρτας, [] = άδειο («Έλα πάλι αύριο»). Στέλνεται και πριν ανοίξει, ώστε το
παιδί να ανοίγει το πακέτο και χωρίς σύνδεση. Χωρίς `reason` (κείμενο της έρευνας) και χωρίς σπανιότητα.
GameStateOut: υπολογίζεται σε κάθε αίτημα, δεν αποθηκεύεται (docs/game/README.md)."""
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class PackOut(BaseModel):
    id: uuid.UUID
    day: date
    opened: bool
    cards: list[str]

    model_config = ConfigDict(json_schema_extra={"examples": [
        {"id": "3f0c2b1e-6a52-4c8e-9a51-2f4a8e0b7c11", "day": "2026-12-22", "opened": False, "cards": ["tomato"]}]})


class TodayOut(BaseModel):
    day: date
    meals: int                  # έως card_rules.MAX_MEALS
    groups: int                 # ενθαρρυνόμενες ομάδες, έως card_rules.MAX_GROUPS


class GameStateOut(BaseModel):
    levels_open: int
    cards: list[str]            # από ανοιγμένα πακέτα, χωρίς τις τρεις αρχικές
    today: TodayOut             # τι μετρά ως τώρα για το αυριανό πακέτο
    next_pack_at: datetime      # UTC· για το «Νέο πακέτο σε: …»

    model_config = ConfigDict(json_schema_extra={"examples": [
        {"levels_open": 9, "cards": ["chickpeas", "tomato"],
         "today": {"day": "2026-12-23", "meals": 2, "groups": 3},
         "next_pack_at": "2026-12-24T01:00:00Z"}]})
