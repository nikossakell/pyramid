"""app/schemas/auth.py — login."""
from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"access_key": "XXXX-XXXX-XXXX"}]})
    # Ελεύθερο κείμενο έως 64 χαρακτήρες: η μορφή ελέγχεται στο service, ώστε κάθε λάθος να παίρνει την ίδια γενική απάντηση (401).
    access_key: str = Field(max_length=64)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MfaChallengeResponse(BaseModel):
    """Κλειδί προσωπικού (κονσόλα): δεύτερο βήμα με κωδικό TOTP στο POST /auth/staff/totp."""
    mfa_required: bool = True
    mfa_token: str
    expires_in: int


class StaffTotpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"mfa_token": "…", "code": "123456"}]})
    mfa_token: str = Field(max_length=2048)
    code: str = Field(max_length=16)          # η μορφή (6 ψηφία) ελέγχεται στο service: λάθος μορφή = λάθος κωδικός


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str
