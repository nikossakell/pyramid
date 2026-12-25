"""GET /cards, POST /cards/{id}/open — μόνο τα πακέτα του ίδιου παιδιού· ξένο ή άγνωστο: 404.
Ένα πακέτο ανά ημέρα από τη νυχτερινή εργασία (Fridge Fight, PACK-01, 2026-12-25)· αν δεν έτρεξε, το φτιάχνει το GET."""
import uuid

from fastapi import APIRouter, HTTPException

from app.db.models import CardDrop
from app.dependencies import CatalogDep, CurrentParticipant, DbDep, NowDep, SettingsDep
from app.schemas.cards import PackOut
from app.services import card_service

router = APIRouter(prefix="/cards", tags=["cards"])


def pack_out(c: CardDrop) -> PackOut:
    return PackOut(id=c.id, day=c.day, opened=c.opened_at is not None, cards=list(c.cards or ()))


@router.get("", response_model=list[PackOut], summary="Τα πακέτα μου")
def list_cards(participant: CurrentParticipant, db: DbDep, catalog: CatalogDep, settings: SettingsDep, now: NowDep):
    card_service.ensure_yesterday_pack(db, catalog, participant, settings, now)
    return [pack_out(c) for c in card_service.list_cards(db, participant)]


@router.post("/{card_id}/open", response_model=PackOut, summary="Άνοιγμα πακέτου")
def open_card(card_id: uuid.UUID, participant: CurrentParticipant, db: DbDep, now: NowDep):
    card = card_service.open_card(db, participant, card_id, now)
    if card is None:
        raise HTTPException(404, "not_found")
    return pack_out(card)
