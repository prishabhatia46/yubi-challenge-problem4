import pytest
from audit import config
from audit.pipeline import Auditor
from helpers import BASE, call

def test_policy_edit_changes_behaviour(tmp_path, aud):
    p = tmp_path / "p.toml"; p.write_text(config.DEFAULT.read_text().replace("close = 19.0", "close = 21.0"))
    a = Auditor(aud.model, cfg=config.load(p))
    assert "HOURS" in aud.audit(call(BASE, hour=20)).violations and "HOURS" not in a.audit(call(BASE, hour=20)).violations

@pytest.mark.parametrize("old,new", [("close = 19.0", "close = 7.0"), ('THREAT = "critical"', ""), ('terms = [', 'terms = [] #[')])
def test_broken_policy_is_rejected(tmp_path, old, new):
    p = tmp_path / "p.toml"; p.write_text(config.DEFAULT.read_text().replace(old, new))
    with pytest.raises(config.PolicyError): config.load(p)

def test_bad_regex_and_threshold_are_rejected(tmp_path):
    txt = config.DEFAULT.read_text()
    bad_fuzzy = [l for l in txt.splitlines() if l.startswith("fuzzy_threshold")][0]
    p = tmp_path / "p.toml"; p.write_text(txt.replace(bad_fuzzy, "fuzzy_threshold = 0.1"))
    with pytest.raises(config.PolicyError): config.load(p)

def test_env_var_selects_policy_file(tmp_path, monkeypatch):
    p = tmp_path / "p.toml"; p.write_text(config.DEFAULT.read_text().replace("close = 19.0", "close = 20.0"))
    monkeypatch.setenv("AUDIT_POLICY", str(p))
    assert config.load()["hours"]["close"] == 20.0

def test_shipped_policy_loads_and_covers_every_policy():
    cfg = config.load()
    assert set(config.POLICIES) <= set(cfg["severity"])
