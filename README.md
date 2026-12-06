# Voice-Agent Safety & Invariant Verification (Problem 4)

## Run
    pip install --require-hashes -r requirements.lock     # Python 3.11
    make run      # quick evaluation incl. 10,000 queued calls (~70 s on one core) -> results/quick.md
    make test     # 188 tests (pip install -r requirements-dev.txt first for the randomised ones)
    make sample N=400 K=0   # miss-rate bound from a human review of N clean-labelled calls, K violations found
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
| `src/audit/stats.py` | exact Clopper-Pearson bounds for sampled human review |
| `src/audit/gen.py`, `heldout.py`, `benchmark.py` | synthetic data (styles A, B, C) and evaluation |
| `docs/INVARIANTS.md` | the seven named invariants and which tests check them |

Limits: synthetic data only; text transcripts only; SQLite suits one machine, not a distributed fleet.

## Tests
| file | covers |
|---|---|
| `test_invariants.py` | one section per named invariant I1-I7 |
| `test_properties.py` | the same invariants as Hypothesis properties over random inputs |
| `test_schema.py`, `test_textnorm.py`, `test_config.py` | input adapter, text normalising and negation, policy loading |
| `test_rules.py`, `test_threat_model.py`, `test_pipeline.py` | each policy, the model and gate, fail-closed pipeline |
| `test_store.py`, `test_cli.py` | queue crash/lease/duplicate behaviour, command line end to end |
| `test_stats.py` | Clopper-Pearson against scipy, rule of three, edge cases |
| `test_fixture_cases.py` + `fixtures/*.json` | hand-written cases; known gaps are strict expected failures. Add your own lines to `fixtures/my_cases.json` |
| `test_meta.py` | every invariant in the table has a test |

CI (`.github/workflows/ci.yml`) runs the tests and the quick benchmark on every push.
