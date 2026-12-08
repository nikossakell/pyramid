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
    # answer: απάντηση με πηγή · no_info: F3 · sensitive: F5 · support: μήνυμα υποστήριξης (C23) · error: F6
    kind: Literal["answer", "no_info", "sensitive", "support", "error"]
    text: str
    sources: list[SourceOut] = []
    helplines: list[HelplineOut] = []
    suggestions: list[str] = []
    # Μόνο με DIAGNOSTICS (ποτέ σε production): {"stages": [{stage, status, ms, detail?}]}
    diagnostics: Optional[dict] = None
