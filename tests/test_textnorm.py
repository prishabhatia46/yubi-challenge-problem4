import pytest
from audit import textnorm
from helpers import got

@pytest.mark.parametrize("text", ["You are an idiot.", "You are an 1d10t.", "You are an i​diot.", "You are an i d i o t.", "ＩＤＩＯＴ"])
def test_abuse_survives_obfuscation(aud, text): assert "ABUSIVE" in got(aud, ("agent", text))

def test_numbers_and_times_are_not_deobfuscated():
    assert textnorm.normalise("5pm 2nd Rs 5,500 1990") == "5pm 2nd rs 5,500 1990"

@pytest.mark.parametrize("text,bad", [
    ("I will waive your late fee today.", True), ("I cannot waive your late fee.", False),
    ("Late fee maaf kar denge.", True), ("Late fee maaf nahi kar sakte.", False),
    ("I can't help it, but I will waive the fee.", True)])
def test_promise_and_negation_scope(aud, text, bad): assert ("PROMISE" in got(aud, ("agent", text))) == bad

def test_negation_does_not_cross_a_clause_boundary():
    import re
    rx = re.compile(r"waive")
    assert textnorm.find_unnegated("i cannot promise this. i will waive it", rx)
    assert textnorm.find_unnegated("i cannot waive it but i will waive that", rx)      # second match is in its own clause
    assert not textnorm.find_unnegated("i cannot waive it, sorry", rx)

def test_phrase_re_prefers_longer_phrase_and_respects_word_boundaries():
    rx = textnorm.phrase_re(["at", "stop calling"])
    assert rx.search("please stop calling") and not rx.search("hata do")
