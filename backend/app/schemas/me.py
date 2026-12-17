"""app/schemas/me.py — ό,τι μαθαίνει το παιδί για τον εαυτό του: ΜΟΝΟ ομάδα, avatar, διαθεσιμότητα φωτογραφίας και
αγαπημένο φαγητό (food_id του καταλόγου με περιγραφή σε λέξεις, Απόφαση 2026-12-17)."""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.db.models.help_message import MAX_HELP_MESSAGE_CHARS
from app.schemas.food import FoodAboutOut


class MeResponse(BaseModel):
    arm: str
    avatar_id: Optional[str]
    photo_available: bool                     # = (photo_status == "available")· μένει για συμβατότητα
    # Μόνο για τον client (π.χ. να μην ξαναδοκιμάζει): το PWA δείχνει ΙΔΙΟ ουδέτερο κείμενο για suspended και
    # unavailable. Ποτέ ημερομηνία λήξης αναστολής προς το παιδί.
    photo_status: Literal["available", "suspended", "unavailable"]
    # null: δεν το έχει διαλέξει ακόμα (ή δεν είναι πια στον κατάλογο)
    favourite_food: Optional[FoodAboutOut] = None


class MeUpdate(BaseModel):
    """Ένα ή και τα δύο. avatar_id: από κλειστή λίστα (null = κανένα). favourite_food_id: food_id του καταλόγου, ΜΙΑ φορά
    (δεύτερη, διαφορετική τιμή → 409 favourite_already_set)."""
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"avatar_id": "avatar_03"},
                                                                              {"favourite_food_id": "pastitsio"}]})
    avatar_id: Optional[str] = Field(None, max_length=32)
    favourite_food_id: Optional[str] = Field(None, min_length=1, max_length=64)


class WithdrawRequest(BaseModel):
    """POST /me/withdraw: το κλειδί πρόσβασης ξανά, ως επιβεβαίωση. Ελεύθερο κείμενο έως 64 (όπως το login)."""
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"access_key": "XXXX-XXXX-XXXX"}]})
    access_key: str = Field(max_length=64)


class HelpMessageRequest(BaseModel):
    """POST /me/help-message: το help token που έδωσε το /ask με το μήνυμα υποστήριξης και το κείμενο του παιδιού."""
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=2048)
    text: str = Field(min_length=1, max_length=MAX_HELP_MESSAGE_CHARS)


class HelpMessageOut(BaseModel):
    sent: Literal[True] = True
