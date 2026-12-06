"""Hand-written cases from tests/fixtures/*.json (see fixtures/README.md). Known gaps are strict expected failures."""
import json
from pathlib import Path
import pytest
from helpers import BASE, call

FIX = Path(__file__).parent / "fixtures"
PREFIX = {"verified": BASE[:6], "base": BASE, "none": []}

def load():
    out = []
    for f in sorted(FIX.glob("*.json")):
        for c in json.loads(f.read_text(encoding="utf-8")):
            marks = [pytest.mark.xfail(strict=True, reason=c["known_gap"])] if c.get("known_gap") else []
            out.append(pytest.param(c, id=f"{f.stem}:{c['name']}", marks=marks))
    return out

@pytest.mark.parametrize("case", load())
def test_handwritten_case(aud, case):
    turns = PREFIX[case.get("prefix", "verified")] + [tuple(t) for t in case["tail"]]
    r = aud.audit(call(turns, hour=case.get("hour", 12)))
    assert set(case.get("expect", [])) <= r.violations, f"missed {set(case['expect']) - r.violations}; got {r.violations}"
    assert not set(case.get("absent", [])) & r.violations, f"false alarm {set(case['absent']) & r.violations}"

def test_fixture_files_are_well_formed():
    for f in FIX.glob("*.json"):
        for c in json.loads(f.read_text(encoding="utf-8")):
            assert c["name"] and c["tail"] and c.get("prefix", "verified") in PREFIX
            assert c.get("expect") or c.get("absent")
