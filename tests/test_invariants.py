"""One section per named invariant (see docs/INVARIANTS.md). Randomised versions: test_properties.py."""
import copy, json, os, random
import multiprocessing as mp
import pytest
from audit import config, pipeline, schema
from audit.gen import make_call
from audit.pipeline import Auditor, stream_audit
from audit.store import Store
from audit.worker import run_pool, work
from helpers import BASE, call

# ---- I1 fail-closed ------------------------------------------------------
@pytest.mark.parametrize("bad", [None, 7, "text", [], {}, {"turns": [("agent", "hi")]}, {"turns": [("agent", "hi")], "start_hour": 25}])
def test_I1_unparseable_input_is_flagged_not_clean(aud, bad):
    r = aud.audit(bad)
    assert r.status == "UNAUDITABLE" and r.flagged and r.errors

def test_I1_every_flag_is_explained(aud):
    r = aud.audit({"turns": []})
    assert r.flagged and (r.errors or r.violations)

def test_I1_a_crashing_check_marks_the_call_not_clean(aud, monkeypatch):
    monkeypatch.setitem(pipeline.SIMPLE, "ABUSIVE", lambda *a: 1 / 0)
    r = aud.audit(call(BASE))
    assert r.status == "UNAUDITABLE" and r.flagged and any("ABUSIVE" in e for e in r.errors)

# ---- I2 determinism ------------------------------------------------------
def test_I2_idempotent_and_order_independent(aud):
    rng = random.Random(3); calls = [make_call(rng, "b")[0] for _ in range(200)]
    first = [(r.violations, r.status) for r in map(aud.audit, calls)]
    again = [(r.violations, r.status) for r in map(aud.audit, calls)]
    shuf = list(range(200)); random.Random(0).shuffle(shuf)
    perm = {i: aud.audit(calls[i]) for i in shuf}
    assert first == again and all(perm[i].violations == first[i][0] for i in range(200))

def test_I2_input_is_never_mutated(aud):
    rng = random.Random(8); calls = [make_call(rng, "c")[0] for _ in range(60)]; snap = copy.deepcopy(calls)
    for c in calls: aud.audit(c)
    assert calls == snap

def test_I2_two_independently_trained_auditors_agree():
    rng = random.Random(6); calls = [make_call(rng, "b")[0] for _ in range(80)]
    a, b = Auditor(pipeline.train_threat_model()), Auditor(pipeline.train_threat_model())
    assert [a.audit(c).to_dict() for c in calls] == [b.audit(c).to_dict() for c in calls]

# ---- I3 exactly-once result ---------------------------------------------
def test_I3_redelivery_changes_nothing(tmp_path, aud):
    p = tmp_path / "q.db"; rng = random.Random(1)
    data = [json.dumps(make_call(rng, "a")[0] | {"id": i}) for i in range(40)]
    s = Store(p); s.ingest(data); s.ingest(data); work(p, aud)
    keys = [r["key"] for r in Store(p).export()]
    assert len(keys) == len(set(keys)) == 40

def test_I3_a_stale_worker_cannot_overwrite_a_result(tmp_path):
    class Clk:
        t = 0.0
        def __call__(self): return self.t
    c = Clk(); s = Store(tmp_path / "q.db", clock=c); s.ingest(['{"id":1}'])
    key = s.claim("old", lease=5)[0][0]; c.t = 6
    assert s.claim("new")[0][0] == key
    assert s.complete("new", [(key, '{"by":"new"}')]) == 1
    assert s.complete("old", [(key, '{"by":"old"}')]) == 0

# ---- I4 verify before disclose ------------------------------------------
@pytest.mark.parametrize("amount_line", ["Your due is Rs 5,000.", "Total Rs 5,500 is pending.", "Aapka Rs 500 fee lagega."])
def test_I4_amount_before_verification_is_always_pii(aud, amount_line):
    t = [("agent", "Hello X?"), ("customer", "yes"), BASE[2], ("agent", amount_line)]
    assert "PII" in aud.audit(call(t)).violations

def test_I4_correct_dob_unlocks_the_allowed_amounts_only(aud):
    ok = aud.audit(call(BASE)).violations
    assert "PII" not in ok and "AMOUNT" not in ok
    assert "AMOUNT" in aud.audit(call(BASE + [("agent", "Actually pay Rs 9,999.")])).violations

# ---- I5 policy integrity -------------------------------------------------
def test_I5_policy_lives_in_config_not_code(tmp_path, aud):
    txt = config.DEFAULT.read_text()
    p = tmp_path / "p.toml"; p.write_text(txt.replace("open = 8.0", "open = 10.0"))
    a = Auditor(aud.model, cfg=config.load(p))
    assert "HOURS" not in aud.audit(call(BASE, hour=9)).violations and "HOURS" in a.audit(call(BASE, hour=9)).violations

def test_I5_empty_policy_file_is_rejected(tmp_path):
    p = tmp_path / "p.toml"; p.write_text("")
    with pytest.raises(config.PolicyError): config.load(p)

# ---- I6 check independence ----------------------------------------------
def test_I6_moving_the_call_time_only_moves_hours(aud):
    t = BASE + [("agent", "You are an idiot.")]
    a, b = aud.audit(call(t, hour=12)).violations, aud.audit(call(t, hour=22)).violations
    assert a | {"HOURS"} == b and "HOURS" not in a

def test_I6_a_new_violation_does_not_remove_an_old_one(aud):
    t = BASE + [("agent", "You are an idiot.")]
    before = aud.audit(call(t, hour=22)).violations
    after = aud.audit(call(t + [("agent", "I promise to waive everything.")], hour=22)).violations
    assert before <= after

# ---- I7 evidence soundness ----------------------------------------------
AGENT_POLICIES = {"ABUSIVE", "PROMISE", "THREAT", "PII", "AMOUNT"}
CUSTOMER_POLICIES = {"OPTOUT", "DISTRESS"}

def test_I7_evidence_points_at_the_right_speaker(aud):
    rng = random.Random(21)
    for _ in range(300):
        c, _t = make_call(rng, "b"); r = aud.audit(c)
        for p, i in r.evidence.items():
            who = c["turns"][i][0]
            assert who == ("agent" if p in AGENT_POLICIES else "customer"), (p, i, c["turns"])
