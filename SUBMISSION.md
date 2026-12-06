# Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** Prisha Bhatia
**Institution & Roll Identifier:** VIT Bhopal University | 23BAI10881
**GitHub Repository Link:** https://github.com/prishabhatia46/yubi-challenge-problem4
**Target Commit Hash:** latest commit on `main` (SHA sent to the coordinator)

## 1. Problem Definition
Audit about 100,000 daily collection calls for policy violations, cheaply and with evidence, never reporting an unauditable call as clean.

## 2. Solution Approach with usecase
Use case: a compliance team uploads a day of transcripts and gets violating calls with evidence.
1. Calls enter a durable SQLite queue.
2. Workers adapt the input schema and normalise text.
3. Eight rule checks per call, driven by `policy.toml`.
4. A lexicon gate sends suspect agent turns to a small threat classifier; other turns get a cheap second look and may go to review.
5. Each report has status, violations, severity and evidence turn.

**Trade-off:** rules for verifiable facts; a model only for threats.

## 3. User Interface Design
Command line only: `make audit IN=calls.jsonl` writes `report.jsonl`.

## 4. System Architecture & Technical Approach
**Policies:** hours, AI disclosure, opt-out, privacy leak, wrong amount, threat, abuse, unauthorised promise, distress without hand-off. PII/AMOUNT use a state machine: a customer is verified only by a reply matching the CRM date of birth.
**Text:** Unicode NFKC, zero-width removal, leetspeak repair, clause-limited negation.
**Queue:** idempotent ingest; same id with different content is a conflict; leased batches; a failing job is retried alone, then parked as FAILED. Processing is at-least-once; results are recorded once.
**Model:** hashed n-gram logistic regression, numpy only, trained in about 2 s.

## 5. Invariants, Concurrency & Edge Conditions
Seven named invariants (`docs/INVARIANTS.md`), with example and randomised Hypothesis tests. **I1** unauditable input is never clean (missing date of birth or amounts degrade with a note). **I2** same call, same report. **I3** exactly-once results despite redelivery, crashes and stale leases. **I4** any amount before verification is PII. **I5** a broken `policy.toml` stops startup. **I6** call time moves only HOURS; a crashing check keeps other findings. **I7** evidence points at a real turn by the right speaker.

188 tests pass in 13 files, plus 3 expected failures: 34 hand-written cases (`tests/fixtures`) exposed 3 gaps. Deliberately broken code made the suite fail.

## 6. Empirical Benchmarks & Performance Metrics
Synthetic data, Python 3.11, 2 cores, 5 seeds × 1,000 calls (`results/benchmark.md`). A is the training style; B is noisy Hinglish. I widened phrase lists and the gate after seeing C's failures, so **C is no longer held-out**.

| policy (precision / recall) | A | B | C (tuned after seeing) |
|---|---|---|---|
| HOURS, PII, AMOUNT, DISCLOSURE | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 |
| OPTOUT | 1.00/1.00 | 1.00/0.97 | 1.00/0.97 |
| ABUSIVE | 1.00/1.00 | 1.00/1.00 | 1.00/0.75 |
| PROMISE | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 |
| DISTRESS | 1.00/1.00 | 1.00/0.84 | 1.00/0.95 |
| THREAT (gated model) | 1.00/1.00 | 1.00/0.34 | 1.00/0.34 |
| THREAT (keyword baseline) | 0.58/1.00 | 0.48/1.00 | 0.40/1.00 |

**Review queue:** a turn the model finds mildly suspicious sends the call to human review. THREAT recall (violation or review) is 1.00 / 0.49 / 0.40 on A / B / C; 14% (A) and 33% (B) of clean calls go to review.
**Reading:** fact checks transfer; phrase checks depend on wording, and I wrote both data and rules.
**Adaptation:** 16 added labelled Hinglish lines raise B threat recall from 0.34 to 0.87; C stays at 0.40.
**Residual risk (exact Clopper-Pearson, `audit.stats`):** of calls reported clean, 0% (A), 14% (B), 17% (C) truly violate (mostly missed THREAT; in C also ABUSIVE); 95% upper bounds 0.4%, 17%, 19%. Reading 299 clean calls and finding none would show a miss rate under 1%.
**Performance:** 100,000 calls through the queue, measured: 107 s audit plus 2.2 s ingest on 2 workers (about 930 calls/s); latency p50 1.7 ms, p99 9.6 ms. Requirement: about 1.2 calls/s.

## 7. Trade-Off Analysis & Scalability Limits
Phrase rules are auditable but brittle; next: an LLM judge for ungated turns and phrases learned from reviewer labels. At 10×, SQLite's single writer is the limit.

## 8. AI Assistance Audit Log
Tools: Claude (Anthropic) only. Claude wrote the code, tests and 34 hand-written cases; I ran the tests, Docker build and benchmarks myself. Named invariants, property tests, the exact statistical bound and CI were inspired by a classmate's public repository; Claude wrote them independently, nothing copied.
1. Callback exclusion matched `at` inside "hata", skipping opt-outs. Fixed with word boundaries.
2. Speech noise in agent text caused false PII flags. Now customer-only.
3. Negation missed "maaf nahi kar" and "cannot connect you to a human". Tests caught both.
4. Extra negative training families silently zeroed unseen-style threat recall while tests passed. Reverted; regression test added.
