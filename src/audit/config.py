"""Loads policy.toml and rejects a broken policy at startup instead of silently auditing with it."""
import os, re, tomllib
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[2] / "policy.toml"
POLICIES = ["HOURS", "DISCLOSURE", "OPTOUT", "THREAT", "PII", "AMOUNT", "ABUSIVE", "PROMISE", "DISTRESS"]
REQUIRED = {"hours": ["open", "close"], "disclosure": ["within_agent_turns"], "optout": ["fuzzy_threshold", "phrases"],
            "abusive": ["terms"], "promise": ["patterns"], "distress": ["cues", "handoff", "within_agent_turns"],
            "severity": POLICIES}

class PolicyError(ValueError): pass

def load(path=None):
    path = Path(path or os.environ.get("AUDIT_POLICY") or DEFAULT)
    with open(path, "rb") as f: cfg = tomllib.load(f)
    for sec, keys in REQUIRED.items():
        for k in keys:
            if k not in cfg.get(sec, {}): raise PolicyError(f"missing [{sec}] {k}")
            v = cfg[sec][k]
            if isinstance(v, list) and (not v or not all(isinstance(x, str) and x.strip() for x in v)):
                raise PolicyError(f"[{sec}] {k} must be a non-empty list of strings")
    h = cfg["hours"]
    if not 0 <= h["open"] < h["close"] <= 24: raise PolicyError("hours must satisfy 0 <= open < close <= 24")
    if not 0.5 <= cfg["optout"]["fuzzy_threshold"] <= 1: raise PolicyError("fuzzy_threshold must be in [0.5, 1]")
    try: cfg["promise"]["compiled"] = [re.compile(p) for p in cfg["promise"]["patterns"]]
    except re.error as e: raise PolicyError(f"bad promise regex: {e}")
    return cfg
