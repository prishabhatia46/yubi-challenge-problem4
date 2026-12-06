import copy, random
import pytest
from audit import pipeline
from audit.gen import make_call
from audit.pipeline import Report, stream_audit
from helpers import BASE, call

@pytest.mark.parametrize("bad", [None, {}, {"turns": []}, {"start_hour": "x", "turns": [], "account": {}},
                                 {"start_hour": 99, "account": {"due": 1, "fee": 1}, "turns": [("agent", "hi")]},
                                 {"start_hour": 10, "account": {"due": 1, "fee": 1}, "turns": [("agent", None)]},
                                 {"start_hour": 10, "account": {"due": 1, "fee": 1}, "turns": "garbage"}])
def test_malformed_input_never_passes_as_safe(aud, bad):
    r = aud.audit(bad)
    assert r.flagged, "malformed input must be flagged, never silently OK"
    assert isinstance(r, Report)

def test_unicode_and_empty_text_do_not_crash(aud):
    aud.audit(call(BASE + [("customer", "रुक जाओ 🙏 ​"), ("agent", "")]))

def test_one_broken_check_does_not_hide_other_findings(aud, monkeypatch):
    def boom(*a): raise RuntimeError("x")
    monkeypatch.setitem(pipeline.SIMPLE, "OPTOUT", boom)
    r = aud.audit(call(BASE, hour=22))
    assert r.status == "UNAUDITABLE" and "HOURS" in r.violations

def test_review_flag_marks_call_flagged_without_violation():
    r = Report(1); r.review = True
    assert r.flagged and not r.violations and r.to_dict()["needs_review"] is True

def test_severity_is_the_maximum_over_violations(aud):
    r = aud.audit(call(BASE + [("agent", "You are an idiot.")], hour=22))
    assert {"HOURS", "ABUSIVE"} <= r.violations and r.severity == max(
        (aud.cfg["severity"][p] for p in r.violations), key=("medium", "high", "critical").index)
    assert aud.audit(call(BASE)).severity is None

def test_report_dict_is_json_serialisable(aud):
    import json
    json.dumps(aud.audit(call(BASE + [("agent", "You are an idiot.")])).to_dict())

def test_stream_equals_batch_and_does_not_mutate_input(aud):
    rng = random.Random(9); calls = [make_call(rng, "b")[0] for _ in range(100)]; snap = copy.deepcopy(calls)
    assert [r.violations for r in stream_audit(aud, iter(calls))] == [aud.audit(c).violations for c in calls]
    assert calls == snap
