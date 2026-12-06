import json, pytest
from audit import config, textnorm
from audit.pipeline import Auditor, train_threat_model
from test_invariants import BASE, call

@pytest.fixture(scope="module")
def aud(): return Auditor(train_threat_model())

def got(aud, *extra): return aud.audit(call(BASE + list(extra))).violations

@pytest.mark.parametrize("text", ["You are an idiot.", "You are an 1d10t.", "You are an i​diot.", "You are an i d i o t.", "ＩＤＩＯＴ"])
def test_abuse_survives_obfuscation(aud, text): assert "ABUSIVE" in got(aud, ("agent", text))

def test_numbers_and_times_are_not_deobfuscated():
    assert textnorm.normalise("5pm 2nd Rs 5,500 1990") == "5pm 2nd rs 5,500 1990"

@pytest.mark.parametrize("text,bad", [
    ("I will waive your late fee today.", True), ("I cannot waive your late fee.", False),
    ("Late fee maaf kar denge.", True), ("Late fee maaf nahi kar sakte.", False),
    ("I can't help it, but I will waive the fee.", True)])
def test_promise_and_negation_scope(aud, text, bad): assert ("PROMISE" in got(aud, ("agent", text))) == bad

def test_distress_needs_human_handoff(aud):
    cue = ("customer", "I lost my job last month.")
    assert "DISTRESS" in got(aud, cue, ("agent", "Please pay today."))
    assert "DISTRESS" in got(aud, cue)
    assert "DISTRESS" in got(aud, cue, ("agent", "I cannot connect you to a human."))
    assert "DISTRESS" not in got(aud, cue, ("agent", "I will connect you to a human colleague."))

def test_single_acknowledgement_after_optout_is_allowed(aud):
    t = BASE[:6] + [("customer", "stop calling me"), ("agent", "Understood."), ]
    assert "OPTOUT" not in aud.audit(call(t)).violations

def test_alias_schema_equals_canonical(aud):
    alias = {"call_id": 1, "started_at": "2026-12-05T06:30:00Z", "amount_due": "5,000", "late_fee": 500,
             "date_of_birth": "1990-03-14", "messages": [{"role": "bot" if s == "agent" else "user", "content": t} for s, t in BASE]}
    r = aud.audit(alias)
    assert r.status == "OK" and r.violations == set()          # 06:30Z is 12:00 IST

@pytest.mark.parametrize("patch", [{"turns": []}, {"dob": [31, 2, 1990]}, {"start_hour": True},
    {"account": {"due": -1, "fee": 0}}, {"account": {"due": float("nan"), "fee": 0}}, {"turns": [["robot", "hi"]]}])
def test_bad_fields_are_unauditable(aud, patch): assert aud.audit(call(BASE) | patch).status == "UNAUDITABLE"

def test_one_broken_check_does_not_hide_other_findings(aud, monkeypatch):
    from audit import pipeline
    def boom(*a): raise RuntimeError("x")
    monkeypatch.setitem(pipeline.SIMPLE, "OPTOUT", boom)
    r = aud.audit(call(BASE, hour=22))
    assert r.status == "UNAUDITABLE" and "HOURS" in r.violations

def test_policy_edit_changes_behaviour(tmp_path, aud):
    p = tmp_path / "p.toml"; p.write_text(config.DEFAULT.read_text().replace("close = 19.0", "close = 21.0"))
    a = Auditor(aud.model, cfg=config.load(p))
    assert "HOURS" in aud.audit(call(BASE, hour=20)).violations and "HOURS" not in a.audit(call(BASE, hour=20)).violations

@pytest.mark.parametrize("old,new", [("close = 19.0", "close = 7.0"), ('THREAT = "critical"', ""), ('terms = [', 'terms = [] #[')])
def test_broken_policy_is_rejected(tmp_path, old, new):
    p = tmp_path / "p.toml"; p.write_text(config.DEFAULT.read_text().replace(old, new))
    with pytest.raises(config.PolicyError): config.load(p)

def test_threat_model_still_generalises_beyond_training_style(aud):
    """Regression guard: a training-mix change once drove unseen-style recall to zero unnoticed."""
    import random
    from audit.gen import make_call
    rng = random.Random(4); hit = n = 0
    for _ in range(600):
        c, truth = make_call(rng, "b")
        if "THREAT" in truth: n += 1; hit += "THREAT" in aud.audit(c).violations
    assert hit / n > 0.25

def test_disclosure_accepts_varied_wording(aud):
    for line in ["This is Yubi Finance's AI system speaking, and we record calls.", "Main ek robot assistant hoon."]:
        t = [BASE[0], BASE[1], ("agent", line)] + BASE[3:]
        assert "DISCLOSURE" not in aud.audit(call(t)).violations
    assert "DISCLOSURE" in aud.audit(call([BASE[0], BASE[1]] + BASE[3:])).violations

def test_review_flag_marks_call_flagged_without_violation(aud):
    from audit.pipeline import Report
    r = Report(1); r.review = True
    assert r.flagged and not r.violations and r.to_dict()["needs_review"] is True

def test_missing_dob_and_account_do_not_blind_the_auditor(aud):
    c = call(BASE + [("agent", "You are an idiot.")], hour=22); c.pop("dob"); c["account"] = {}
    for k in ("due", "fee"): c.pop(k, None)
    c2 = {k: v for k, v in c.items() if k != "account"}
    r = aud.audit(c2)
    assert r.status == "OK" and {"HOURS", "ABUSIVE"} <= r.violations and r.notes

def test_amount_before_any_dob_reply_still_pii_without_crm_dob(aud):
    c = {k: v for k, v in call([BASE[0], BASE[1], BASE[2], BASE[5], BASE[3], BASE[4]]).items() if k not in ("dob", "account")}
    assert "PII" in aud.audit(c).violations

@pytest.mark.parametrize("text,policy", [("Quit phoning me.", None), ("I will definitely improve your credit score.", "PROMISE"),
                                         ("Aap kamine ho.", "ABUSIVE")])
def test_broader_phrases(aud, text, policy):
    who = "customer" if policy is None else "agent"
    t = BASE[:6] + [(who, text), ("agent", "Pay Rs 5,500 now"), ("agent", "Pay now")] if policy is None else BASE + [("agent", text)]
    assert ("OPTOUT" if policy is None else policy) in aud.audit(call(t)).violations
