# Hand-written cases

Each file is a JSON list. One case:

    {"name": "short id", "prefix": "verified", "hour": 12,
     "tail": [["customer", "Phone mat karna dobara"], ["agent", "Pay Rs 5,500 now"], ["agent", "Pay now"]],
     "expect": ["OPTOUT"], "absent": [], "known_gap": null}

- `prefix`: `verified` = greeting, disclosure, correct date of birth and the amount already done (default);
  `base` = the whole clean call; `none` = `tail` is the complete transcript.
- `expect` must all be reported; `absent` must not be reported.
- `known_gap`: a note when the auditor currently gets the case wrong. Such a case is an expected failure; if it starts
  passing the suite fails until the note is removed, so the list cannot go stale.

`claude_cases.json` was written by Claude. `my_cases.json` is for your own lines (empty on purpose).
