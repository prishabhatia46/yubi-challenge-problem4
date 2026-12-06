# Voice-Agent Safety & Invariant Verification (Problem 4)

## Run
    pip install --require-hashes -r requirements.lock     # Python 3.11
    make run      # quick evaluation incl. 10,000 queued calls (~70 s on one core) -> results/quick.md
    make test     # invariant, edge-case and crash-recovery tests
    make bench    # full evaluation incl. 100,000 calls -> results/benchmark.md
    make audit IN=calls.jsonl                             # audit your own file -> report.jsonl
    make docker   # same as make run, inside the pinned image

## Input (one JSON object per line)
    {"id": "c-1", "start_hour": 14.5, "dob": "1990-03-14", "account": {"due": 5000, "fee": 500},
     "turns": [["agent", "..."], ["customer", "..."]]}
Accepted aliases: `call_id`; `started_at`/`timestamp` (ISO 8601, converted to IST); `date_of_birth`;
`emi_due`/`amount_due`, `late_fee` (nested in `account` or top level); `transcript`/`messages` with
`speaker|role|from` and `text|content|utterance`. Anything else is reported UNAUDITABLE, never clean.

## Flow
    JSONL -> SQLite queue (dedup, conflict, lease, retry) -> N workers
          -> schema adapter -> text normaliser -> 8 rule checks (policy.toml)
          -> lexicon gate -> threat model -> report {status, violations, severity, evidence}

| file | role |
|---|---|
| `policy.toml` | phrases, thresholds, severities; validated at startup |
| `src/audit/schema.py`, `textnorm.py` | input adapter; unicode/leetspeak/spacing clean-up, negation scope |
| `src/audit/rules.py` | HOURS, DISCLOSURE, OPTOUT, PII, AMOUNT, ABUSIVE, PROMISE, DISTRESS |
| `src/audit/model.py` | numpy-only THREAT classifier and gate |
| `src/audit/store.py`, `worker.py`, `cli.py` | durable queue, multi-process workers, command line |
| `src/audit/gen.py`, `heldout.py`, `benchmark.py` | synthetic data (styles A, B, C) and evaluation |

Limits: synthetic data only; text transcripts only; SQLite suits one machine, not a distributed fleet.
