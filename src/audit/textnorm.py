"""Text canonicalisation and negation scope, used by the lexical policies."""
import re, unicodedata

LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
ORDINAL = re.compile(r"^\d+(st|nd|rd|th|am|pm|k|rs|emi)?$")
SPACED = re.compile(r"\b(?:[a-z][ .\-_*]){3,}[a-z]\b")
BEFORE = {"no", "not", "never", "cannot", "cant", "dont", "wont", "without", "neither", "nobody"}
AFTER = {"nahi", "nahin", "mat", "never"}

def _token(t):
    if ORDINAL.match(t) or not re.search(r"[a-z]", t) or not re.search(r"[0-9@$]", t): return t
    return t.translate(LEET) if sum(c.isalpha() for c in t) >= 2 else t

def normalise(text):
    t = unicodedata.normalize("NFKC", text)
    t = "".join(c for c in t if unicodedata.category(c) != "Cf").casefold()    # zero-width etc.
    t = t.replace("'", "").replace("’", "")
    t = " ".join(_token(x) for x in t.split())
    return SPACED.sub(lambda m: re.sub(r"[^a-z]", "", m.group()), t)

def negated(text, start, end):
    """Is the match text[start:end] negated within its own clause? English negates before, Hindi after."""
    left = re.split(r"[.,;!?]|\bbut\b|\blekin\b", text[:start])[-1].split()[-6:]
    right = re.split(r"[.,;!?]|\bbut\b|\blekin\b", text[end:])[0].split()[:3]
    inside = text[start:end].split()
    return bool(BEFORE & set(left)) or bool(AFTER & set(right)) or bool((AFTER | {"not"}) & set(inside))

def find_unnegated(text, pattern):
    return any(not negated(text, m.start(), m.end()) for m in pattern.finditer(text))

def phrase_re(phrases):
    return re.compile(r"\b(?:" + "|".join(re.escape(p) for p in sorted(phrases, key=len, reverse=True)) + r")\b")
