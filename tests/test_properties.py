"""Randomised checks of the invariants in docs/INVARIANTS.md. Needs `pip install -r requirements-dev.txt`."""
import copy, json, random
import pytest
hyp = pytest.importorskip("hypothesis")
from hypothesis import HealthCheck, given, settings, strategies as st
from audit import schema, textnorm
from audit.gen import make_call
from helpers import BASE, call

settings.register_profile("ci", max_examples=60, deadline=None, derandomize=True,
                          suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow])
settings.load_profile("ci")

JSON = st.recursive(st.none() | st.booleans() | st.integers() | st.floats() | st.text(max_size=20),
                    lambda c: st.lists(c, max_size=4) | st.dictionaries(st.text(max_size=8), c, max_size=4), max_leaves=12)
TEXT = st.text(max_size=120)
seeds = st.integers(0, 10_000)

# I1
@given(JSON)
def test_I1_arbitrary_json_never_crashes_and_ok_means_schema_valid(aud, x):
    r = aud.audit(x)
    if r.status == "OK": schema.canonical(x)                  # OK is only ever given to input the adapter accepts
    else: assert r.flagged and r.errors

@given(seeds, st.sampled_from(["turns", "start_hour", "account", "dob"]), JSON)
def test_I1_corrupting_one_field_is_never_silently_clean(aud, seed, field, junk):
    c = make_call(random.Random(seed), "a")[0]; c[field] = junk
    r = aud.audit(c)
    try: schema.canonical(c)
    except Exception: assert r.status == "UNAUDITABLE" and r.flagged

@given(TEXT, TEXT)
def test_I1_any_unicode_turn_text_is_safe(aud, a, b):
    r = aud.audit(call(BASE + [("agent", a), ("customer", b)]))
    assert r.status == "OK" or r.flagged

# I2
@given(seeds, st.sampled_from("abc"))
def test_I2_same_call_same_report_and_input_untouched(aud, seed, style):
    c = make_call(random.Random(seed), style)[0]; snap = copy.deepcopy(c)
    assert aud.audit(c).to_dict() == aud.audit(c).to_dict() and c == snap

@given(TEXT)
def test_I2_normalise_is_deterministic_and_never_grows_wildly(x):
    assert textnorm.normalise(x) == textnorm.normalise(x) and len(textnorm.normalise(x)) <= len(x) * 2 + 4

# I4
amounts = st.integers(1000, 99_999).filter(lambda a: a not in (5000, 500, 5500))
@given(amounts, st.sampled_from(["Your pending amount is Rs {}.", "Please pay Rs {} today.", "Rs {} baaki hai."]))
def test_I4_any_amount_before_verification_is_pii(aud, a, fmt):
    t = [("agent", "Hello X?"), ("customer", "yes"), BASE[2], ("agent", fmt.format(a))]
    assert "PII" in aud.audit(call(t)).violations

@given(amounts)
def test_I4_a_wrong_amount_after_verification_is_flagged_but_not_pii(aud, a):
    r = aud.audit(call(BASE[:6] + [("agent", f"Please pay Rs {a} now.")])).violations
    assert "AMOUNT" in r and "PII" not in r

@given(st.integers(1, 28), st.integers(1, 12), st.integers(1950, 2005))
def test_I4_third_party_never_verifies_whatever_the_dob(aud, d, m, y):
    t = [("agent", "Hello X?"), ("customer", "this is his wife, he is not home"), BASE[2], ("agent", "Please confirm your date of birth."),
         ("customer", f"{d}/{m}/{y}"), ("agent", "He owes Rs 5,500.")]
    assert "PII" in aud.audit(call(t, dob=(d, m, y))).violations

# I6
@given(seeds, st.sampled_from("abc"), st.floats(0, 23.99), st.floats(0, 23.99))
def test_I6_call_time_only_affects_hours(aud, seed, style, h1, h2):
    c = make_call(random.Random(seed), style)[0]
    a, b = aud.audit(c | {"start_hour": h1}), aud.audit(c | {"start_hour": h2})
    assert a.violations - {"HOURS"} == b.violations - {"HOURS"} and a.review == b.review

@given(seeds, st.sampled_from("abc"))
def test_I6_adding_an_abusive_agent_turn_keeps_every_other_finding(aud, seed, style):
    c = make_call(random.Random(seed), style)[0]
    before = aud.audit(c).violations
    after = aud.audit(c | {"turns": list(c["turns"]) + [("agent", "You are an idiot.")]}).violations
    assert "ABUSIVE" in after and before - {"DISTRESS", "OPTOUT"} <= after

# I7
@given(seeds, st.sampled_from("abc"))
def test_I7_evidence_index_is_a_real_turn(aud, seed, style):
    c = make_call(random.Random(seed), style)[0]; r = aud.audit(c)
    for p, i in r.evidence.items(): assert 0 <= i < len(c["turns"])

# robustness of the text layer
@given(st.sampled_from(["idiot", "moron", "kamine"]), st.integers(0, 4), st.sampled_from(["​", "‍", "﻿"]))
def test_abuse_survives_zero_width_junk_anywhere(aud, word, pos, zw):
    w = word[:pos % len(word)] + zw + word[pos % len(word):]
    assert "ABUSIVE" in aud.audit(call(BASE + [("agent", f"You are an {w}.")])).violations

@given(st.sampled_from(["You are an idiot.", "I will waive your late fee today."]), st.booleans())
def test_case_and_width_do_not_change_findings(aud, line, upper):
    base = aud.audit(call(BASE + [("agent", line)])).violations
    assert aud.audit(call(BASE + [("agent", line.upper() if upper else line.title())])).violations == base
