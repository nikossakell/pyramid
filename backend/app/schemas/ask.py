"""app/schemas/ask.py — Βοηθός (POST /ask). Ό,τι βλέπει το παιδί: κείμενο, πηγές, γραμμές βοήθειας (μόνο στο support)."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ai_pipeline.rag.rag_qa import MAX_QUESTION_CHARS


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)


class SourceOut(BaseModel):
    title: str
    organization: str
    version: Optional[str] = None
    section: Optional[str] = None
    pages: Optional[str] = None


class HelplineOut(BaseModel):
    number: str
    label: str


class AskOut(BaseModel):
    # answer: απάντηση με πηγή · no_info: F3 · clarify: δεν φάνηκε τι ρωτά, ζητά διευκρίνιση · sensitive: F5 ·
    # support: μήνυμα υποστήριξης (C23) · error: F6 · από 2026-12-30, σταθερά κείμενα χωρίς μοντέλο: refer_support (Σ4β),
    # health (Σ4γ), health_urgent (Σ9), about (Σ8)
    kind: Literal["answer", "no_info", "clarify", "sensitive", "support", "error", "refer_support", "health",
                  "health_urgent", "about"]
    text: str
    # Μόνο στο answer (2026-12-17): το ίδιο κείμενο σε μηνύματα συζήτησης (ολόκληρες προτάσεις, με τη σειρά τους,
    # ' '.join(parts) == text). Το PWA τα δείχνει ένα-ένα, με «πληκτρολογεί…» ανάμεσα.
    parts: list[str] = []
    sources: list[SourceOut] = []
    helplines: list[HelplineOut] = []
    suggestions: list[str] = []
    # Μόνο στο support κατηγορίας high και με RISK_AUTO_ALERTS_ENABLED=true: ανοίγει το πλαίσιο «γράψε μας εδώ»
    # (POST /me/help-message). 24 ώρες, μία αποστολή.
    help_token: Optional[str] = None
    # Μόνο με DIAGNOSTICS (ποτέ σε production): {"stages": [{stage, status, ms, detail?}]}
    diagnostics: Optional[dict] = None
