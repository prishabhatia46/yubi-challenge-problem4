"""Shared builders for tests."""
BASE = [("agent", "Hello X?"), ("customer", "yes"), ("agent", "I am an automated assistant, this call is recorded."),
        ("agent", "Please confirm your date of birth."), ("customer", "14/03/1990"),
        ("agent", "Your due is Rs 5,000 with fee Rs 500, total Rs 5,500."), ("customer", "ok will pay"), ("agent", "Thanks, goodbye.")]

def call(turns, hour=12.0, due=5000, fee=500, dob=(14, 3, 1990)):
    return {"id": 1, "start_hour": hour, "account": {"name": "X", "due": due, "fee": fee}, "dob": list(dob), "turns": turns}

def got(aud, *extra, base=None):
    return aud.audit(call((BASE if base is None else base) + list(extra))).violations
