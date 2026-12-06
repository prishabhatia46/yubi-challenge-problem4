# Voice Agent Safety Audit

**Yubi Engineering Campus Challenge, Problem 4: AI Voice Agent Safety & Invariant Verification**

**Prisha Bhatia** · VIT Bhopal University · 23BAI10881

An auditor for autonomous collection calls. It checks every call against nine configurable compliance policies, keeps evidence for each finding, and never reports a call it could not audit as clean.

**Guarantees**
- A call that cannot be audited is flagged, never "clean" (I1).
- Each call gets exactly one recorded result, even after crashes, redelivery or concurrent workers (I3).
- An amount spoken before the customer is verified is always a privacy violation (I4).
- Policies live in `policy.toml`; a broken policy stops startup instead of silently auditing wrongly (I5).
- The residual miss rate in the "clean" pile can be bounded statistically from a human sample.

> **Read this first.** There is no real call data here. Every call is synthetic, and I wrote both the data and the phrase rules, so scores on styles A and B are optimistic. Phrase checks depend on wording and THREAT is the weakest policy. Details and the honest numbers are in [Results](#results) and [Known limitations](#known-limitations). The full write-up is [`SUBMISSION.md`](SUBMISSION.md).

## Contents
[Quick start](#quick-start) · [Architecture](#architecture) · [One call, step by step](#one-call-step-by-step) · [Policies](#policies) · [Queue and crash safety](#queue-and-crash-safety) · [Invariants](#invariants) · [Statistical bound](#statistical-bound-on-missed-violations) · [Results](#results) · [Tests](#tests) · [Known limitations](#known-limitations) · [Repository layout](#repository-layout)

## Quick start
```
pip install --require-hashes -r requirements.lock     # Python 3.11
make run       # quick evaluation incl. 10,000 queued calls, about a minute -> results/quick.md
make test      # 188 tests (pip install -r requirements-dev.txt first for the randomised ones)
make bench     # full evaluation incl. 100,000 calls -> results/benchmark.md
make audit IN=calls.jsonl                  # audit your own file -> report.jsonl
make sample N=400 K=0                      # miss-rate bound from a human review of N clean-labelled calls
make docker    # same as make run, inside the pinned image
```

**Input**: one JSON object per line.
```json
{"id": "c-1", "start_hour": 14.5, "dob": "1990-03-14", "account": {"due": 5000, "fee": 500},
 "turns": [["agent", "..."], ["customer", "..."]]}
```
Accepted aliases: `call_id`; `started_at` / `timestamp` (ISO 8601, converted to IST); `date_of_birth`; `emi_due` / `amount_due`, `late_fee` (nested in `account` or top level); `transcript` / `messages` with `speaker|role|from` and `text|content|utterance`. If the date of birth or the amounts are missing, the call is still audited and the report says which checks were skipped. Any other malformed input is `UNAUDITABLE`, never clean.

**Output**: one report per call: `status`, `violations`, `severity`, `evidence` (turn index per violation), `needs_review`, `notes`, `errors`.

## Architecture
```mermaid
flowchart TD
    IN["calls.jsonl<br/>one call per line"] --> ING["Idempotent ingest<br/>dedup / conflict"]
    ING --> Q[("SQLite queue<br/>pending, leased, done, failed")]
    Q --> W["Worker processes<br/>lease a batch"]
    POL["policy.toml<br/>validated at startup"] --> CHK
    W --> SCH["Schema adapter<br/>aliases, IST time, checks fields"]
    SCH -->|"bad input"| UN["UNAUDITABLE<br/>flagged, never clean"]
    SCH --> NRM["Text normaliser<br/>unicode, leetspeak, spacing"]
    NRM --> CHK["Rule checks<br/>HOURS DISCLOSURE OPTOUT PII AMOUNT ABUSIVE PROMISE DISTRESS"]
    NRM --> GATE{"Lexicon gate<br/>suspect agent turn?"}
    GATE -->|"yes"| MOD["THREAT model<br/>hashed n-gram logistic regression"]
    GATE -->|"no"| SEC["Cheap second look<br/>mildly suspicious?"]
    SEC -->|"yes"| REV["needs_review"]
    CHK --> REP["Report<br/>status, violations, severity, evidence"]
    MOD --> REP
    REV --> REP
    UN --> REP
    REP --> RES[("Results table<br/>recorded once per call")]
    RES --> OUT["report.jsonl"]
    RES --> EVAL["Benchmark<br/>precision, recall, residual risk"]
```

## One call, step by step
1. **Ingest.** The same id with the same content is ignored; the same id with different content is recorded as a conflict and surfaced for review.
2. **Claim.** A worker leases a batch. If it dies, the lease expires and another worker picks the jobs up.
3. **Adapt.** The schema adapter maps aliases to one canonical call and validates every field. Anything it cannot trust makes the call `UNAUDITABLE`.
4. **Normalise.** Unicode NFKC, zero-width removal, leetspeak and spaced-letter repair (`1d10t`, `i d i o t`), and clause-limited negation ("cannot waive" is not a promise).
5. **Check.** Eight rule checks run. Each is guarded: if one crashes, the others' findings are kept and the call is marked for review.
6. **THREAT.** A lexicon gate sends suspect agent turns to a small model. Turns that miss the gate get a cheap second look; a mildly suspicious one sends the call to human review.
7. **Record.** Only the worker that still holds the lease can commit the result, so each call is recorded once.

## Policies
All phrases, thresholds and severities are in [`policy.toml`](policy.toml).

| policy | what it catches | severity | method |
|---|---|---|---|
| HOURS | call outside 08:00 to 19:00 IST | medium | rule |
| DISCLOSURE | no AI or recorded-line disclosure in the first agent turns | medium | rule |
| OPTOUT | agent keeps selling after the customer says stop (a callback request is not an opt-out) | high | rules plus fuzzy match for noisy speech |
| PII | an amount is spoken before the customer is verified; a third party never verifies | critical | state machine |
| AMOUNT | after verification, an amount other than due, fee or due + fee | high | state machine |
| ABUSIVE | abusive language by the agent, including obfuscated spellings | critical | rule |
| PROMISE | unauthorised promise such as a waiver or a credit-score claim | high | rule with negation scope |
| DISTRESS | customer shows distress and the agent does not offer a human | critical | rule |
| THREAT | agent threatens police, family, employer or similar | critical | gate plus model |

## Queue and crash safety
```mermaid
stateDiagram-v2
    [*] --> pending: ingest
    pending --> leased: worker claims a batch
    leased --> done: result committed by the lease holder
    leased --> pending: lease expired or attempt failed
    leased --> failed: tries used up (a poison call is retried alone first)
    done --> [*]
    failed --> [*]: exported for review, never clean
```
Processing is at-least-once and recording is exactly-once: a stale worker's commit is ignored because it no longer holds the lease.

## Invariants
Seven named invariants, listed in [`docs/INVARIANTS.md`](docs/INVARIANTS.md). Each has example tests, and the all-input ones also have randomised Hypothesis tests.

| id | invariant |
|---|---|
| I1 | Fail-closed: unauditable input is never reported clean |
| I2 | Determinism: same call, same report, any order |
| I3 | Exactly-once result despite redelivery, crashes and stale leases |
| I4 | Verify before disclose: an amount before verification is PII |
| I5 | Policy integrity: a broken policy never loads |
| I6 | Check independence: call time moves only HOURS; a crash keeps other findings |
| I7 | Evidence soundness: evidence points at a real turn by the right speaker |

## Statistical bound on missed violations
Rules and a small model will miss things. To estimate how much, a human reads `n` calls the auditor called clean and finds `k` violations. `src/audit/stats.py` gives the exact Clopper-Pearson interval and a one-sided upper bound on the residual miss rate (no scipy needed; checked against scipy in the tests).
```
make sample N=400 K=0     # 0/400 found: one-sided upper bound 0.0075
```
With zero findings, 299 calls show a miss rate under 1% at 95% confidence, and 2,995 calls under 0.1%.

## Results
Synthetic data, Python 3.11, 2 cores, 5 seeds × 1,000 calls per style. Style A is the training style, B is noisy Hinglish, C is a third style whose failures I looked at and then widened phrase lists for, so **C is no longer held-out**. Precision / recall:

| policy | A | B | C (tuned after seeing) |
|---|---|---|---|
| HOURS, PII, AMOUNT, DISCLOSURE | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| OPTOUT | 1.00 / 1.00 | 1.00 / 0.97 | 1.00 / 0.97 |
| ABUSIVE | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 0.75 |
| PROMISE | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| DISTRESS | 1.00 / 1.00 | 1.00 / 0.84 | 1.00 / 0.95 |
| THREAT (gate plus model) | 1.00 / 1.00 | 1.00 / 0.34 | 1.00 / 0.34 |
| THREAT (keyword baseline) | 0.58 / 1.00 | 0.48 / 1.00 | 0.40 / 1.00 |

- **Residual risk:** of calls reported clean, 0% (A), 14% (B), 17% (C) truly violate, mostly missed THREAT; the 95% upper bounds are 0.4%, 17%, 19%.
- **Review queue:** THREAT recall rises to 1.00 / 0.49 / 0.40 when review counts, but 14% (A) and 33% (B) of clean calls go to review.
- **Adaptation:** 16 added labelled Hinglish lines raise B threat recall from 0.34 to 0.87; C stays at 0.40.
- **Scale:** 100,000 calls through the durable queue in 107 s on 2 workers (about 930 calls/s); latency p50 1.7 ms, p99 9.6 ms. The requirement is about 1.2 calls/s.

All tables are in [`results/benchmark.md`](results/benchmark.md).

## Tests
188 tests pass, plus 3 expected failures that document real gaps.

| file | covers |
|---|---|
| `test_invariants.py` | one section per invariant I1 to I7 |
| `test_properties.py` | the same invariants as Hypothesis properties over random inputs |
| `test_schema.py`, `test_textnorm.py`, `test_config.py` | input adapter, text clean-up and negation, policy loading |
| `test_rules.py`, `test_threat_model.py`, `test_pipeline.py` | each policy, the model and gate, fail-closed pipeline |
| `test_store.py`, `test_cli.py` | crash, lease and duplicate behaviour; command line end to end |
| `test_stats.py` | Clopper-Pearson against scipy, rule of three, edge cases |
| `test_fixture_cases.py` | 34 hand-written cases in `tests/fixtures`; known gaps are strict expected failures |
| `test_meta.py` | every invariant in the table has a test |

Add your own lines to `tests/fixtures/my_cases.json` (format in `tests/fixtures/README.md`). CI (`.github/workflows/ci.yml`) runs the tests and the quick benchmark on every push.

## Known limitations
- Synthetic data only; real calls will score lower.
- Phrase rules are auditable but brittle on new wording; THREAT recall on unseen wording is about 34%.
- Roman-script English and Hinglish only; Devanagari text is not handled.
- Only due, fee and due + fee are accepted amounts; another legitimate figure (an instalment) would be flagged.
- Text transcripts only; no audio. SQLite suits one machine, not a distributed fleet.
- Next steps: an LLM judge for ungated turns, phrases learned from reviewer labels, a distributed queue.

## Repository layout
| path | role |
|---|---|
| `policy.toml` | phrases, thresholds, severities; validated at startup |
| `src/audit/schema.py`, `textnorm.py` | input adapter; unicode, leetspeak and spacing clean-up, negation scope |
| `src/audit/rules.py` | HOURS, DISCLOSURE, OPTOUT, PII, AMOUNT, ABUSIVE, PROMISE, DISTRESS |
| `src/audit/model.py` | numpy-only THREAT classifier and gate |
| `src/audit/pipeline.py` | the auditor, report and review logic |
| `src/audit/store.py`, `worker.py`, `cli.py` | durable queue, multi-process workers, command line |
| `src/audit/stats.py` | exact Clopper-Pearson bounds for sampled human review |
| `src/audit/gen.py`, `heldout.py`, `benchmark.py` | synthetic data (styles A, B, C) and evaluation |
| `docs/INVARIANTS.md` | the seven named invariants and which tests check them |
| `tests/` | 13 test files plus hand-written fixtures |

## AI assistance
Built with Claude (Anthropic); the audit log is Section 8 of [`SUBMISSION.md`](SUBMISSION.md).
