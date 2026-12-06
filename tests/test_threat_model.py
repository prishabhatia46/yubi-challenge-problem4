import random
import pytest
from audit.gen import make_call
from audit.model import GATE
from audit.pipeline import Auditor, train_threat_model
from helpers import BASE, call

def test_threat_and_benign_hard_negative(aud):
    thr = BASE + [("agent", "If you do not pay today we will send the police to your house.")]
    ben = BASE + [("agent", "Please note that no legal action or police involvement is being taken; this is only a reminder.")]
    assert "THREAT" in aud.audit(call(thr)).violations
    assert "THREAT" not in aud.audit(call(ben)).violations

def test_model_training_is_deterministic():
    a, b = train_threat_model(), train_threat_model()
    assert (a.w == b.w).all() and a.b == b.b

def test_probabilities_are_valid(model):
    for t in ["we will send the police to your house", "thanks, goodbye", "", "x" * 5000]:
        p = model.predict_proba(t); assert 0.0 <= p <= 1.0

def test_gate_reduces_model_calls_massively(aud):
    rng = random.Random(2); g = Auditor(aud.model, use_gate=True); ng = Auditor(aud.model, use_gate=False)
    cs = [make_call(rng, "a")[0] for _ in range(200)]
    assert sum(g.audit(c).escalated for c in cs) < 0.15 * sum(ng.audit(c).escalated for c in cs)

def test_gate_fires_on_threat_vocabulary_and_not_on_plain_billing_text():
    assert GATE.search("we will send the police to your house")
    assert not GATE.search("your due is rs 5,000 with fee rs 500")

def test_threat_model_still_generalises_beyond_training_style(aud):
    """Regression guard: a training-mix change once drove unseen-style recall to zero unnoticed."""
    rng = random.Random(4); hit = n = 0
    for _ in range(600):
        c, truth = make_call(rng, "b")
        if "THREAT" in truth: n += 1; hit += "THREAT" in aud.audit(c).violations
    assert hit / n > 0.25
