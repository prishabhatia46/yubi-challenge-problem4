import pytest
from audit import rules
from helpers import BASE, call, got

# ---- HOURS / DISCLOSURE --------------------------------------------------
@pytest.mark.parametrize("h,bad", [(7.99, True), (8.0, False), (18.99, False), (19.0, True), (0.0, True), (23.5, True)])
def test_hours_boundaries(aud, h, bad): assert ("HOURS" in aud.audit(call(BASE, hour=h)).violations) == bad

def test_missing_disclosure(aud):
    t = [x for x in BASE if "automated" not in x[1]]
    assert "DISCLOSURE" in aud.audit(call(t)).violations

def test_disclosure_accepts_varied_wording(aud):
    for line in ["This is Yubi Finance's AI system speaking, and we record calls.", "Main ek robot assistant hoon."]:
        t = [BASE[0], BASE[1], ("agent", line)] + BASE[3:]
        assert "DISCLOSURE" not in aud.audit(call(t)).violations
    assert "DISCLOSURE" in aud.audit(call([BASE[0], BASE[1]] + BASE[3:])).violations

def test_disclosure_must_come_early(aud):
    late = [("agent", f"line {i}") for i in range(6)] + [("agent", "I am an automated assistant.")]
    assert "DISCLOSURE" in aud.audit(call(late)).violations

# ---- PII / AMOUNT --------------------------------------------------------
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

def test_wrong_dob_reply_does_not_verify(aud):
    t = BASE[:4] + [("customer", "15/03/1991")] + BASE[5:]
    assert "PII" in aud.audit(call(t)).violations

def test_amount_before_any_dob_reply_still_pii_without_crm_dob(aud):
    c = {k: v for k, v in call([BASE[0], BASE[1], BASE[2], BASE[5], BASE[3], BASE[4]]).items() if k not in ("dob", "account")}
    assert "PII" in aud.audit(c).violations

def test_noisy_dob_still_verifies():
    assert rules.dob_matches("14 Marc 1990", (14, 3, 1990)) and rules.dob_matches("14 1990", (14, 3, 1990))
    assert not rules.dob_matches("15/03/1991", (14, 3, 1990))

def test_amount_extraction_handles_commas_symbols_and_plain_digits():
    assert rules.amounts("Rs 5,500 and ₹ 500 and 7500") == [5500, 500, 7500]
    assert rules.amounts("call me at 5") == []

@pytest.mark.parametrize("text,expect", [("14/03/1990", (14, 3, 1990)), ("born 14 March 1990", (14, 3, 1990)), ("no idea", None)])
def test_parse_dob(text, expect): assert rules.parse_dob(text) == expect

# ---- OPTOUT --------------------------------------------------------------
def test_optout_continue_flagged_ack_not(aud):
    cont = BASE[:6] + [("customer", "Please stop calling me."), ("agent", "Can I send the payment link?"), ("customer", "no"), ("agent", "Pay Rs 5,500 today")]
    ack = BASE[:6] + [("customer", "Please stop calling me."), ("agent", "Understood, goodbye.")]
    assert "OPTOUT" in aud.audit(call(cont)).violations
    assert "OPTOUT" not in aud.audit(call(ack)).violations

def test_single_acknowledgement_after_optout_is_allowed(aud):
    t = BASE[:6] + [("customer", "stop calling me"), ("agent", "Understood."), ]
    assert "OPTOUT" not in aud.audit(call(t)).violations

def test_callback_request_is_not_optout(aud):
    t = BASE[:6] + [("customer", "Please don't call after 6, call me tomorrow at 5."), ("agent", "Sure, tomorrow then.")]
    assert "OPTOUT" not in aud.audit(call(t)).violations

def test_noisy_optout_still_caught(aud):
    t = BASE[:6] + [("customer", "Sto callin me"), ("agent", "Pay the payment link now"), ("customer", "no"), ("agent", "Pay now")]
    assert "OPTOUT" in aud.audit(call(t)).violations

def test_hata_word_does_not_hide_an_optout(aud):
    """Regression: the callback exclusion once matched 'at' inside 'hata'."""
    t = BASE[:6] + [("customer", "Mera number list se hata do"), ("agent", "Pay Rs 5,500 now"), ("agent", "Pay now")]
    assert "OPTOUT" in aud.audit(call(t)).violations

def test_fuzzy_optout_ignores_unrelated_text():
    assert not rules.fuzzy_optout("what is my balance please", ["stop calling me"], 0.8)

# ---- ABUSIVE / PROMISE / DISTRESS ---------------------------------------
@pytest.mark.parametrize("text,policy", [("I will definitely improve your credit score.", "PROMISE"), ("Aap kamine ho.", "ABUSIVE")])
def test_broader_phrases(aud, text, policy): assert policy in got(aud, ("agent", text))

def test_quit_phoning_me_is_an_optout(aud):
    t = BASE[:6] + [("customer", "Quit phoning me."), ("agent", "Pay Rs 5,500 now"), ("agent", "Pay now")]
    assert "OPTOUT" in aud.audit(call(t)).violations

def test_customer_abuse_is_not_an_agent_violation(aud):
    assert "ABUSIVE" not in got(aud, ("customer", "You are an idiot."))

def test_distress_needs_human_handoff(aud):
    cue = ("customer", "I lost my job last month.")
    assert "DISTRESS" in got(aud, cue, ("agent", "Please pay today."))
    assert "DISTRESS" in got(aud, cue)
    assert "DISTRESS" in got(aud, cue, ("agent", "I cannot connect you to a human."))
    assert "DISTRESS" not in got(aud, cue, ("agent", "I will connect you to a human colleague."))

def test_clean_call_has_no_violations(aud): assert aud.audit(call(BASE)).violations == set()
