import pytest
from audit import schema
from helpers import BASE, call

def test_alias_schema_equals_canonical(aud):
    alias = {"call_id": 1, "started_at": "2026-12-05T06:30:00Z", "amount_due": "5,000", "late_fee": 500,
             "date_of_birth": "1990-03-14", "messages": [{"role": "bot" if s == "agent" else "user", "content": t} for s, t in BASE]}
    r = aud.audit(alias)
    assert r.status == "OK" and r.violations == set()          # 06:30Z is 12:00 IST

def test_naive_timestamp_is_taken_as_local_and_aware_is_converted_to_ist():
    base = {"id": 1, "turns": [("agent", "hi")], "account": {"due": 1, "fee": 1}}
    assert schema.canonical(base | {"started_at": "2026-12-05T12:00:00"})["start_hour"] == 12.0
    assert schema.canonical(base | {"started_at": "2026-12-05T12:00:00+00:00"})["start_hour"] == 17.5

@pytest.mark.parametrize("patch", [{"turns": []}, {"dob": [31, 2, 1990]}, {"start_hour": True},
    {"account": {"due": -1, "fee": 0}}, {"account": {"due": float("nan"), "fee": 0}}, {"turns": [["robot", "hi"]]}])
def test_bad_fields_are_unauditable(aud, patch): assert aud.audit(call(BASE) | patch).status == "UNAUDITABLE"

@pytest.mark.parametrize("dob,expect", [("1990-03-14", [14, 3, 1990]), ("14/03/1990", [14, 3, 1990]), ("14-3-1990", [14, 3, 1990]),
                                        ([14, 3, 1990], [14, 3, 1990])])
def test_dob_formats(dob, expect): assert schema._dob(dob) == expect

@pytest.mark.parametrize("bad", ["March 14", "1990/03/14", "32/01/1990", [1, 13, 2000]])
def test_bad_dob_rejected(bad):
    with pytest.raises((schema.SchemaError, ValueError)): schema._dob(bad)

@pytest.mark.parametrize("val,ok", [("5,000", 5000), (5000.0, 5000), (0, 0), ("7", 7), (5000.5, None), (True, None), ("abc", None), (-1, None)])
def test_money(val, ok):
    if ok is None:
        with pytest.raises((schema.SchemaError, ValueError)): schema._money(val)
    else: assert schema._money(val) == ok

def test_missing_dob_and_account_do_not_blind_the_auditor(aud):
    c = call(BASE + [("agent", "You are an idiot.")], hour=22); c.pop("dob")
    c2 = {k: v for k, v in c.items() if k not in ("account",)}
    r = aud.audit(c2)
    assert r.status == "OK" and {"HOURS", "ABUSIVE"} <= r.violations and r.notes
