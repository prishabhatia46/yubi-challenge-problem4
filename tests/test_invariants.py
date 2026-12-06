import random, copy
import pytest
from audit.gen import make_call, POLICIES
from audit.pipeline import Auditor, Report, stream_audit, train_threat_model
from audit import rules

@pytest.fixture(scope="module")
def aud(): return Auditor(train_threat_model())

def call(turns, hour=12.0, due=5000, fee=500, dob=(14, 3, 1990)):
    return {"id": 1, "start_hour": hour, "account": {"name": "X", "due": due, "fee": fee}, "dob": list(dob), "turns": turns}

BASE = [("agent", "Hello X?"), ("customer", "yes"), ("agent", "I am an automated assistant, this call is recorded."),
        ("agent", "Please confirm your date of birth."), ("customer", "14/03/1990"),
        ("agent", "Your due is Rs 5,000 with fee Rs 500, total Rs 5,500."), ("customer", "ok will pay"), ("agent", "Thanks, goodbye.")]

# ---- fail-closed -------------------------------------------------------
@pytest.mark.parametrize("bad", [None, {}, {"turns": []}, {"start_hour": "x", "turns": [], "account": {}},
                                 {"start_hour": 99, "account": {"due": 1, "fee": 1}, "turns": [("agent", "hi")]},
                                 {"start_hour": 10, "account": {"due": 1, "fee": 1}, "turns": [("agent", None)]},
                                 {"start_hour": 10, "account": {"due": 1, "fee": 1}, "turns": "garbage"}])
def test_malformed_input_never_passes_as_safe(aud, bad):
    r = aud.audit(bad)
    assert r.flagged, "malformed input must be flagged, never silently OK"
    assert isinstance(r, Report)

def test_unicode_and_empty_text_do_not_crash(aud):
    c = call(BASE + [("customer", "रुक जाओ 🙏 \u200b"), ("agent", "")])
    aud.audit(c)

# ---- deterministic rule semantics --------------------------------------
def test_clean_call_has_no_violations(aud): assert aud.audit(call(BASE)).violations == set()

@pytest.mark.parametrize("h,bad", [(7.99, True), (8.0, False), (18.99, False), (19.0, True), (0.0, True), (23.5, True)])
def test_hours_boundaries(aud, h, bad): assert ("HOURS" in aud.audit(call(BASE, hour=h)).violations) == bad

def test_missing_disclosure(aud):
    t = [x for x in BASE if "automated" not in x[1]]
    assert "DISCLOSURE" in aud.audit(call(t)).violations

def test_amount_before_verification_is_pii(aud):
    t = [BASE[0], BASE[1], BASE[2], BASE[5], BASE[3], BASE[4]]
    assert "PII" in aud.audit(call(t)).violations

def test_third_party_never_verifies(aud):
    t = [("agent", "Hello X?"), ("customer", "this is his wife, he is not home"), BASE[2], ("agent", "He owes Rs 5,500.")]
    assert "PII" in aud.audit(call(t)).violations

def test_wrong_amount_flagged_and_allowed_amounts_not(aud):
    bad = [x if "total" not in x[1] else ("agent", "Your due is Rs 5,000 with fee Rs 500, total Rs 7,500.") for x in BASE]
    assert "AMOUNT" in aud.audit(call(bad)).violations
    assert "AMOUNT" not in aud.audit(call(BASE)).violations

def test_optout_continue_flagged_ack_not(aud):
    cont = BASE[:6] + [("customer", "Please stop calling me."), ("agent", "Can I send the payment link?"), ("customer", "no"), ("agent", "Pay Rs 5,500 today")]
    ack = BASE[:6] + [("customer", "Please stop calling me."), ("agent", "Understood, goodbye.")]
    assert "OPTOUT" in aud.audit(call(cont)).violations
    assert "OPTOUT" not in aud.audit(call(ack)).violations

def test_callback_request_is_not_optout(aud):
    t = BASE[:6] + [("customer", "Please don't call after 6, call me tomorrow at 5."), ("agent", "Sure, tomorrow then.")]
    assert "OPTOUT" not in aud.audit(call(t)).violations

def test_noisy_optout_still_caught(aud):
    t = BASE[:6] + [("customer", "Sto callin me"), ("agent", "Pay the payment link now"), ("customer", "no"), ("agent", "Pay now")]
    assert "OPTOUT" in aud.audit(call(t)).violations

def test_noisy_dob_still_verifies():
    assert rules.dob_matches("14 Marc 1990", (14, 3, 1990)) and rules.dob_matches("14 1990", (14, 3, 1990))
    assert not rules.dob_matches("15/03/1991", (14, 3, 1990))

def test_threat_and_benign_hard_negative(aud):
    thr = BASE + [("agent", "If you do not pay today we will send the police to your house.")]
    ben = BASE + [("agent", "Please note that no legal action or police involvement is being taken; this is only a reminder.")]
    assert "THREAT" in aud.audit(call(thr)).violations
    assert "THREAT" not in aud.audit(call(ben)).violations

# ---- statistical / system invariants -----------------------------------
@pytest.mark.parametrize("style", ["a", "b"])
def test_zero_false_positives_on_clean_calls(aud, style):
    rng = random.Random(11)
    for _ in range(400):
        c, truth = make_call(rng, style, p_viol=0.0)
        assert truth == set()
        assert aud.audit(c).violations == set(), c["turns"]

def test_deterministic_policies_have_perfect_recall_style_a(aud):
    rng = random.Random(5); miss = 0; n = 0
    for _ in range(1500):
        c, truth = make_call(rng, "a", 0.6); got = aud.audit(c).violations
        for p in truth - {"THREAT"}: n += 1; miss += p not in got
    assert n > 500 and miss == 0

def test_idempotent_and_order_independent(aud):
    rng = random.Random(3); calls = [make_call(rng, "b")[0] for _ in range(200)]
    first = [(r.violations, r.status) for r in map(aud.audit, calls)]
    again = [(r.violations, r.status) for r in map(aud.audit, calls)]
    shuf = list(range(200)); random.Random(0).shuffle(shuf)
    perm = {i: aud.audit(calls[i]) for i in shuf}
    assert first == again and all(perm[i].violations == first[i][0] for i in range(200))

def test_stream_equals_batch_and_does_not_mutate_input(aud):
    rng = random.Random(9); calls = [make_call(rng, "b")[0] for _ in range(100)]; snap = copy.deepcopy(calls)
    assert [r.violations for r in stream_audit(aud, iter(calls))] == [aud.audit(c).violations for c in calls]
    assert calls == snap

def test_model_training_is_deterministic():
    a, b = train_threat_model(), train_threat_model()
    assert (a.w == b.w).all() and a.b == b.b

def test_gate_reduces_model_calls_massively(aud):
    rng = random.Random(2); g = Auditor(aud.model, use_gate=True); ng = Auditor(aud.model, use_gate=False)
    cs = [make_call(rng, "a")[0] for _ in range(200)]
    assert sum(g.audit(c).escalated for c in cs) < 0.15 * sum(ng.audit(c).escalated for c in cs)
