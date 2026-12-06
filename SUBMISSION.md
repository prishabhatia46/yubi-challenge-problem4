# Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** Prisha Bhatia
**Institution & Roll Identifier:** VIT Bhopal University | 23BAI10881
**GitHub Repository Link:** https://github.com/prishabhatia46/yubi-challenge-problem4
**Target Commit Hash:** d271b9c (code commit; final SHA sent to coordinator)

## 1. Problem Definition
Audit about 100,000 daily autonomous collection calls for policy violations, cheaply and with evidence, without ever reporting an unauditable call as clean.

## 2. Solution Approach with usecase
Use case: a compliance team uploads a day of transcripts and gets violating calls with evidence.
1. Calls enter a durable SQLite queue.
2. Workers adapt the input schema and normalise text.
3. Eight deterministic checks run on every call, driven by `policy.toml`.
4. A lexicon gate sends suspect agent turns to a small threat classifier; other turns get a cheap second look and may be queued for review.
5. Each report has status, violations, severity and evidence turn.

**Trade-off:** rules for verifiable facts; a model only for threats.

## 3. User Interface Design
Command line only: `make audit IN=calls.jsonl` writes `report.jsonl`.

## 4. System Architecture & Technical Approach
**Policies:** calling hours, AI disclosure, opt-out, privacy leak, wrong amount, threat, abusive language, unauthorised promise, distress without human hand-off. PII/AMOUNT use a state machine: the customer is verified only when the reply matches the CRM date of birth; amounts before that are leaks.
**Text:** Unicode NFKC, zero-width removal, leetspeak and spaced-letter repair, clause-limited negation (English before, Hindi after).
**Queue:** idempotent ingest; same id with different content is recorded as a conflict; leased batches; a job from a failed attempt is retried alone, then parked as FAILED. Processing is at-least-once; results are recorded exactly once.
**Model:** hashed word and character n-gram logistic regression, numpy only, trained in about 2 s.

## 5. Invariants, Concurrency & Edge Conditions
- Missing CRM date of birth or amounts degrade gracefully (noted in the report; other checks still run). Other schema errors give UNAUDITABLE; a crashing check keeps other findings and marks the call for review.
- A broken policy file stops startup.
- A real killed process loses no calls; concurrent workers record each call once; stale leases cannot commit.
- No false positives on 400 clean calls each in styles A and B.
- Edge tests: hour boundaries, impossible dates, NaN amounts, unknown speakers, negated promises, obfuscated abuse.

## 6. Empirical Benchmarks & Performance Metrics
Synthetic data, Python 3.11, 2 cores, 5 seeds × 1,000 calls (tables: `results/benchmark.md`). A is the training style; B is noisy Hinglish. C was written after the first rule version, then I widened phrase lists and the gate after seeing its failures, so **C is no longer held-out**.

| policy (precision / recall) | A | B | C (tuned after seeing) |
|---|---|---|---|
| HOURS, PII, AMOUNT, DISCLOSURE | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 |
| OPTOUT | 1.00/1.00 | 1.00/0.97 | 1.00/0.97 |
| ABUSIVE | 1.00/1.00 | 1.00/1.00 | 1.00/0.75 |
| PROMISE | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 |
| DISTRESS | 1.00/1.00 | 1.00/0.84 | 1.00/0.95 |
| THREAT (gated model) | 1.00/1.00 | 1.00/0.34 | 1.00/0.34 |
| THREAT (keyword baseline) | 0.58/1.00 | 0.48/1.00 | 0.40/1.00 |

**Review queue:** an ungated turn the model finds mildly suspicious marks the call for human review. THREAT recall (violation or review) is 1.00 / 0.49 / 0.40 on A / B / C, but 14% (A) and 33% (B) of clean calls go to review.
**Reading:** structured-fact checks transfer; phrase checks depend on wording. High A/B scores partly reflect that I wrote both data and rules.
**Adaptation:** 16 added labelled Hinglish lines raise B threat recall from 0.34 to 0.87; C stays at 0.40. THREAT is the weakest policy.
**Performance:** 100,000 calls through the queue, measured: 116 s audit plus 2.7 s ingest on 2 workers (about 860 calls/s); latency p50 1.8 ms, p99 9.4 ms. Requirement: about 1.2 calls/s.

## 7. Trade-Off Analysis & Scalability Limits
Phrase rules are auditable but brittle; next: an LLM judge for ungated turns and phrases learned from reviewer labels. At 10×, SQLite's single writer and the review queue become limits; move to a distributed queue and partitioned storage.

## 8. AI Assistance Audit Log
Tools: Claude (Anthropic) only; no other AI tool was used. Claude wrote the code; I ran the tests, Docker build and benchmarks myself.
1. AI-written callback exclusion matched `at` inside "hata", skipping valid opt-outs. Fixed with word boundaries.
2. AI added speech noise to agent text, causing false PII flags. Noise is now customer-only.
3. Negation missed "maaf nahi kar" (negator inside the match) and "cannot connect you to a human" (window too short). Tests caught both.
4. Adding more negative families to training silently drove unseen-style threat recall to zero while all tests passed. Reverted and added a regression test.
