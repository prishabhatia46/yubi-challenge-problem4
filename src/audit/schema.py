"""Input adapter: accepts common field aliases and returns one canonical call, or raises SchemaError."""
import math, re
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
AGENT = {"agent", "bot", "assistant", "ai"}
CUSTOMER = {"customer", "user", "borrower", "caller", "human"}

class SchemaError(ValueError): pass

def _first(d, *keys):
    for k in keys:
        if k in d and d[k] is not None: return d[k]
    raise SchemaError(f"missing field: one of {keys}")

def _money(v):
    if isinstance(v, str): v = v.replace(",", "").strip()
    if isinstance(v, bool): raise SchemaError("bad amount")
    x = float(v)
    if not math.isfinite(x) or x < 0 or x != int(x): raise SchemaError("amounts must be whole non-negative rupees")
    return int(x)

def _hour(c):
    if "start_hour" in c:
        h = c["start_hour"]
        if isinstance(h, bool) or not isinstance(h, (int, float)) or not 0 <= h < 24: raise SchemaError("bad start_hour")
        return float(h)
    t = datetime.fromisoformat(str(_first(c, "started_at", "timestamp")).replace("Z", "+00:00"))
    if t.tzinfo: t = t.astimezone(IST)           # naive timestamps are taken as already local
    return t.hour + t.minute / 60 + t.second / 3600

def _dob(v):
    if isinstance(v, str):
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", v)
        if m: v = [m[3], m[2], m[1]]
        else:
            m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", v)
            if not m: raise SchemaError("bad dob")
            v = [m[1], m[2], m[3]]
    d, mo, y = (int(x) for x in v)
    datetime(y, mo, d)
    return [d, mo, y]

def _turn(t):
    if isinstance(t, dict): who, text = _first(t, "speaker", "role", "from"), _first(t, "text", "content", "utterance")
    else: who, text = t
    if not isinstance(text, str) or not isinstance(who, str): raise SchemaError("turn speaker/text must be strings")
    w = who.strip().lower()
    if w in AGENT: return ("agent", text)
    if w in CUSTOMER: return ("customer", text)
    raise SchemaError(f"unknown speaker {who!r}")

def canonical(c):
    if not isinstance(c, dict): raise SchemaError("call must be an object")
    turns = _first(c, "turns", "transcript", "messages")
    if not isinstance(turns, list) or not turns: raise SchemaError("transcript must be a non-empty list")
    acc = c.get("account", c)
    if not isinstance(acc, dict): raise SchemaError("account must be an object")
    try: account = {"due": _money(_first(acc, "due", "emi_due", "amount_due")), "fee": _money(_first(acc, "fee", "late_fee"))}
    except SchemaError as e:
        if "missing field" not in str(e): raise
        account = None                     # no CRM amounts supplied: AMOUNT cannot be checked, other checks still run
    dob = None
    if any(k in c and c[k] is not None for k in ("dob", "date_of_birth")): dob = _dob(_first(c, "dob", "date_of_birth"))
    notes = [n for n, v in (("no account amounts: AMOUNT not checked", account), ("no CRM dob: verification judged from the reply only", dob)) if v is None]
    return {"id": c.get("id", c.get("call_id")), "start_hour": _hour(c), "account": account, "dob": dob,
            "turns": [_turn(t) for t in turns], "notes": notes}
