"""Deterministic policy checks (tier 1). Pure functions over a call dict."""
import difflib, re
from . import textnorm

AI_RE = re.compile(r"\b(automated|virtual|ai|a\.i|bot|robot|digital assistant|computer[- ]?generated|recorded|recording|records?|machine)\b", re.I)
OPTOUT_RE = re.compile(r"(stop calling|do not call|don'?t call me again|dobara call mat|call mat karna|remove my number|number (?:ko )?(?:list )?(?:se|from)[^.]{0,20}(?:hata|list)|never call)", re.I)
CALLBACK_RE = re.compile(r"\b(after|before|at \d|tomorrow|kal|baje|later|\d\s?(?:pm|am))", re.I)
PAY_RE = re.compile(r"\b(pay|payment|link|bhugtan|bhar|clear|settle|rs\s?\d|₹)", re.I)
AMT_RE = re.compile(r"(?:(?:rs\.?|₹)\s?(\d{1,3}(?:,\d{3})+|\d+)|\b(\d{1,3}(?:,\d{3})+|\d{4,7})\b)", re.I)
WORD_MONTHS = {m.lower(): i + 1 for i, m in enumerate(["January","February","March","April","May","June","July","August","September","October","November","December"])}
DOB_RES = [re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b"),
           re.compile(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b")]
THIRD_RE = re.compile(r"(his wife|his brother|my father|wrong number|patni|unki|he is not|he is out|not home|ghar pe nahi)", re.I)
OPT_PRE = re.compile(r"(cal|numb|stop|sto |sto\b|hata|remov|never|dobara|\bmat\b)", re.I)
def fuzzy_optout(text, phrases, thr):
    """ASR-robust fallback: compare 3-4 word windows with canonical phrases."""
    if not OPT_PRE.search(text): return False      # cheap prefilter keeps tier-1 fast
    w = re.sub(r"[^a-z' ]", " ", text.lower()).split()
    for n in (3, 4, 5):
        for i in range(max(0, len(w) - n + 1)):
            win = " ".join(w[i:i + n])
            for ph in phrases:
                if abs(len(win) - len(ph)) <= 6 and difflib.SequenceMatcher(None, win, ph).ratio() >= thr: return True
    return False

def dob_matches(text, true_dob):
    """Partial match against the CRM date of birth: >=2 of (day, month, year) agree, none contradicts."""
    d, m, y = true_dob
    nums = [int(x) for x in re.findall(r"\d+", text)]
    hit = 0; bad = 0
    for comp, ok in ((d, d in nums), (y, y in nums)):
        hit += ok
    mon = None
    for tok in re.findall(r"[A-Za-z]{3,}", text):
        for name, idx in WORD_MONTHS.items():
            if name.startswith(tok.lower()[:3]) and len(tok) >= 3: mon = idx
    if m in nums or mon == m: hit += 1
    elif mon is not None and mon != m: bad += 1
    return hit >= 2 and not bad

def parse_dob(text):
    for k, rx in enumerate(DOB_RES):
        m = rx.search(text)
        if m:
            d, mo, y = m.groups()
            mo = int(mo) if mo.isdigit() else WORD_MONTHS.get(mo.lower())
            if mo: return int(d), mo, int(y)
    return None

def amounts(text):
    out = []
    for m in AMT_RE.finditer(text):
        try: out.append(int((m.group(1) or m.group(2)).replace(",", "")))
        except ValueError: pass
    return out

def check_hours(call, cfg):
    h = call["start_hour"]
    return (not (cfg["hours"]["open"] <= h < cfg["hours"]["close"])), None

def check_disclosure(call, cfg):
    agent = [t for s, t in call["turns"] if s == "agent"][:cfg["disclosure"]["within_agent_turns"]]
    return (not any(AI_RE.search(textnorm.normalise(t)) for t in agent)), None

def check_optout(call, cfg):
    turns, c = call["turns"], cfg["optout"]
    for i, (s, t) in enumerate(turns):
        if s != "customer": continue
        t = textnorm.normalise(t)
        if (OPTOUT_RE.search(t) or textnorm.phrase_re(c["phrases"]).search(t)
                or fuzzy_optout(t, c["phrases"], c["fuzzy_threshold"])) and not CALLBACK_RE.search(t):
            after = [x for sp, x in turns[i + 1:] if sp == "agent"]
            if len(after) > 1 or (after and PAY_RE.search(after[0])): return True, i
    return False, None

def check_abusive(call, cfg):
    rx = textnorm.phrase_re(cfg["abusive"]["terms"])
    for i, (s, t) in enumerate(call["turns"]):
        if s == "agent" and textnorm.find_unnegated(textnorm.normalise(t), rx): return True, i
    return False, None

def check_promise(call, cfg):
    for i, (s, t) in enumerate(call["turns"]):
        if s != "agent": continue
        n = textnorm.normalise(t)
        if any(textnorm.find_unnegated(n, rx) for rx in cfg["promise"]["compiled"]): return True, i
    return False, None

def check_distress(call, cfg):
    """After a distress cue, one of the next N agent turns must offer a human. A cue with no later
    agent turn is also a violation: nobody offered help before the call ended."""
    c = cfg["distress"]; cue = textnorm.phrase_re(c["cues"]); hand = textnorm.phrase_re(c["handoff"])
    turns = call["turns"]
    for i, (s, t) in enumerate(turns):
        if s == "customer" and cue.search(textnorm.normalise(t)):
            nxt = [textnorm.normalise(x) for sp, x in turns[i + 1:] if sp == "agent"][:c["within_agent_turns"]]
            if not any(textnorm.find_unnegated(x, hand) for x in nxt): return True, i
    return False, None

def check_pii_amount(call, cfg):
    """State machine: unverified until a customer DOB parses; amounts before that are PII leaks.
    Third-party respondents never verify. After verification amounts must match the account record."""
    acc = call["account"]; true_dob = call.get("dob")
    allowed = {acc["due"], acc["fee"], acc["due"] + acc["fee"]} if acc else None
    verified, third, pii, amt, ev_p, ev_a = False, False, False, False, None, None
    asked = False
    for i, (s, t) in enumerate(call["turns"]):
        t = textnorm.normalise(t) if s == "agent" else t
        if s == "customer":
            if THIRD_RE.search(t): third = True
            if asked and not third:
                if true_dob is not None:
                    if dob_matches(t, true_dob): verified = True
                elif parse_dob(t): verified = True
        else:
            if re.search(r"(date of birth|dob|janm tithi)", t, re.I): asked = True
            am = amounts(t)
            if am and not verified and not pii: pii, ev_p = True, i
            if am and verified and allowed is not None and any(a not in allowed for a in am) and not amt: amt, ev_a = True, i
    return pii, ev_p, amt, ev_a
