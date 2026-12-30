"""GET /game/state — Fridge Fight (docs/game/README.md): πόσες πίστες έχουν ανοίξει, ποιες κάρτες έχει το παιδί από
ανοιγμένα πακέτα, τι μετρά ως τώρα η σημερινή ημέρα για το αυριανό πακέτο, και πότε έρχεται το επόμενο. Υπολογίζονται σε κάθε αίτημα· τίποτα δεν
αποθηκεύεται και το παιχνίδι δεν στέλνει τίποτα πίσω (ούτε χρόνο, ούτε νίκες). Ίδια πρόσβαση με το /cards."""
from fastapi import APIRouter

from app.core.clock import local_today
from app.dependencies import CatalogDep, CurrentParticipant, DbDep, NowDep, SettingsDep
from app.schemas.cards import GameStateOut, TodayOut
from app.services import card_service

router = APIRouter(prefix="/game", tags=["cards"])


@router.get("/state", response_model=GameStateOut, summary="Fridge Fight: ανοιχτές πίστες, κάρτες, σημερινή ημέρα")
def game_state(participant: CurrentParticipant, db: DbDep, catalog: CatalogDep, settings: SettingsDep, now: NowDep):
    s = card_service.game_state(db, catalog, participant, local_today(settings.tz, now))
    return GameStateOut(levels_open=s.levels_open, cards=s.cards,
                        today=TodayOut(day=s.day, meals=s.meals, groups=s.groups),
                        next_pack_at=card_service.next_pack_at(settings, now))
