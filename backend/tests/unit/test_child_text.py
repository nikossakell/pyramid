"""Ο ένας κανονικοποιητής (child_text) και οι έννοιες (patterns): ό,τι γράφει ένα παιδί βγάζει το ίδιο κλειδί."""
import pytest

from ai_pipeline.text.child_text import sound_key, to_greek, words
from ai_pipeline.text.patterns import any_match, compile_all


def hit(pattern: str, text: str) -> bool:
    return any_match(compile_all([pattern]), words(text))


@pytest.mark.parametrize("a, b", [
    ("η", "ι"), ("υ", "ι"), ("ει", "ι"), ("οι", "ι"), ("ω", "ο"), ("αι", "ε"), ("κοκκαλα", "κοκαλα"), ("αυγο", "αβγο"),
    ("ευχη", "εφχι"),
])
def test_sound_key(a, b):
    assert sound_key(a) == sound_key(b)


@pytest.mark.parametrize("text", ["θέλω να πεθάνω", "θελο να πεθανο", "ΘΕΛΩ ΝΑ ΠΕΘΑΝΩ!!!", "thelw na pethanw", "8elw na pe8anw",
                                  "θελωωωω να πεθανωωω", "θelw να pe8ανω", "θέλω να πεθάνω 😢", "thelo na pethano"])
def test_every_spelling_matches_the_same_concept(text):
    assert hit("θελω ~2 πεθαν*", text)


@pytest.mark.parametrize("pattern, text", [
    ("δεν", "δν"), ("γιατι", "γτ"), ("τιποτα", "τπτ"), ("χερι", "xeri"), ("ξερω", "ksero"), ("ξερω", "xero"),
    ("φακεσ", "fakes"), ("ψωμι", "pswmi"), ("οτι", "ό,τι"),
])
def test_abbreviations_and_greeklish(pattern, text):
    assert hit(pattern, text)


def test_gap_does_not_cross_a_sentence_and_is_limited():
    assert hit("θελω ~2 πεθαν*", "θέλω απλά να πεθάνω")
    assert not hit("θελω ~2 πεθαν*", "Θέλω πίτσα. Πεθαίνω της πείνας")
    assert not hit("θελω ~1 πεθαν*", "θέλω ένα δύο τρία πεθαίνω")


def test_one_typo_only_in_long_words():
    assert hit("εξαφανιστω", "εξαφανηστωω") and hit("εξαφανιστω", "εξαφνιστω")
    assert not hit("γαλα", "γατα") and not hit("κοιλιακοι", "κυριακη")


def test_greek_text_stays_greek():
    assert to_greek("Τι έχουν οι φακές;").lower().startswith("τι έχουν") and to_greek("ti exoun") == "τι εχουν"


def test_empty_and_symbols():
    assert words("") == [] or all(w is not None for w in words(""))
    assert not hit("θελω", "😀 !!! ...")
