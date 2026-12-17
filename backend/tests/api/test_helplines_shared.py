"""Οι γραμμές βοήθειας του PWA (μενού «Γραμμές υποστήριξης», frontend/src/lib/helplines.ts) είναι ΟΙ ΙΔΙΕΣ με το μήνυμα
υποστήριξης του Βοηθού (rag_qa.HELPLINES): γραμμές για παιδιά και εφήβους, ποτέ 112 (Απόφαση 2026-12-17)."""
import re
from pathlib import Path

from ai_pipeline.rag.rag_qa import HELPLINES

FRONTEND = Path(__file__).resolve().parents[3] / "frontend" / "src" / "lib" / "helplines.ts"


def test_frontend_helplines_match_the_support_message():
    text = FRONTEND.read_text(encoding="utf-8")
    pairs = re.findall(r"\{\s*number:\s*'(\d+)',\s*label:\s*'([^']*)'\s*\}", text)
    assert pairs == [(h["number"], h["label"]) for h in HELPLINES]
    assert "112" not in {n for n, _ in pairs}
