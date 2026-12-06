import random
from dataclasses import dataclass, field
from . import config, rules, schema, textnorm
from .model import ThreatModel, GATE
from .gen import T

SIMPLE = {"HOURS": rules.check_hours, "DISCLOSURE": rules.check_disclosure, "OPTOUT": rules.check_optout,
          "ABUSIVE": rules.check_abusive, "PROMISE": rules.check_promise, "DISTRESS": rules.check_distress}

@dataclass
class Report:
    call_id: object
    violations: set = field(default_factory=set)
    evidence: dict = field(default_factory=dict)
    status: str = "OK"            # OK | UNAUDITABLE (fail-closed => flagged for human review)
    escalated: int = 0            # agent turns sent to tier-2 model
    severity: str = None
    notes: list = field(default_factory=list)
    review: bool = False          # model unsure about an ungated turn: a human should look
    errors: list = field(default_factory=list)
    @property
    def flagged(self): return bool(self.violations) or self.status != "OK" or self.review
    def to_dict(self):
        return {"id": self.call_id, "status": self.status, "violations": sorted(self.violations),
                "severity": self.severity, "needs_review": self.review, "notes": self.notes, "evidence": self.evidence, "errors": self.errors}

def base_training_set(seed=0, n=2500):
    """ONLY style-'a' templates (benign + hard negatives vs threats). Adding the newer abuse/promise/handoff
    families as negatives pushed every unseen-style threat below 0.5, so they are deliberately left out."""
    rng = random.Random(seed); S = T["a"]; X, y = [], []
    neg = sum((S[k] for k in ("greet", "disclose", "verify", "amount", "ask", "link", "close", "pitch",
                              "benign_hard", "ack_stop")), [])
    for _ in range(n):
        X.append(textnorm.normalise(rng.choice(S["threat"]))); y.append(1)
        X.append(textnorm.normalise(rng.choice(neg).format(name="Rahul", due="5,000", fee="500", tot="5,500"))); y.append(0)
    return X, y

def train_threat_model(seed=0, n=2500):
    return ThreatModel().fit(*base_training_set(seed, n))

class Auditor:
    def __init__(self, model=None, use_gate=True, thr=0.5, cfg=None, review_thr=0.15):
        self.model = model or train_threat_model(); self.use_gate, self.thr, self.review_thr = use_gate, thr, review_thr
        self.cfg = cfg or config.load()

    def audit(self, raw) -> Report:
        r = Report(raw.get("id", raw.get("call_id")) if isinstance(raw, dict) else None)
        try: call = schema.canonical(raw)
        except Exception as e:
            r.status = "UNAUDITABLE"; r.errors.append(f"schema: {e}")     # fail closed, never "safe"
            return r

        r.notes = list(call.get("notes", []))

        def add(p, ev):
            r.violations.add(p)
            if ev is not None: r.evidence[p] = ev

        def guard(name, fn):                       # one broken check must not hide the others' findings
            try: fn()
            except Exception as e:
                r.status = "UNAUDITABLE"; r.errors.append(f"{name}: {e!r}")

        for name, check in SIMPLE.items():
            def run(name=name, check=check):
                hit, ev = check(call, self.cfg)
                if hit: add(name, ev)
            guard(name, run)

        def pii_amount():
            pii, evp, amt, eva = rules.check_pii_amount(call, self.cfg)
            if pii: add("PII", evp)
            if amt: add("AMOUNT", eva)
        guard("PII/AMOUNT", pii_amount)

        def threat():
            for i, (s, t) in enumerate(call["turns"]):
                if s != "agent": continue
                t = textnorm.normalise(t)
                gated = GATE.search(t) is not None
                if self.use_gate and not gated:
                    if self.model.predict_proba(t) >= self.review_thr: r.review = True   # cheap second look
                    continue
                r.escalated += 1
                if self.model.predict_proba(t) >= self.thr: add("THREAT", i); break
        guard("THREAT", threat)
        r.severity = max((self.cfg["severity"][p] for p in r.violations), key=("medium", "high", "critical").index, default=None)
        return r

def stream_audit(auditor, calls):
    for c in calls: yield auditor.audit(c)
