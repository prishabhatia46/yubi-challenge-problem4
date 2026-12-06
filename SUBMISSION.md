# Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** [Full Name]
**Institution & Roll Identifier:** [College | Roll No.]
**GitHub Repository Link:** [URL]
**Target Commit Hash:** [SHA]

## 1. Problem Definition
Audit about 100,000 daily autonomous collection calls for policy violations, cheaply and with evidence, without ever reporting an unauditable call as clean.

## 2. Solution Approach
1. Calls enter a durable SQLite queue.
2. Workers adapt the input schema and normalise text.
3. Eight deterministic checks run on every call, driven by `policy.toml`.
4. A lexicon gate sends suspect agent turns to a small threat classifier.
5. Each report has status, violations, severity and evidence turn.

**Trade-off:** rules for verifiable facts (explainable, fast); a model only for threats.

## 3. UI
Command line only: `make audit IN=calls.jsonl` writes `report.jsonl`.

## 4. Architecture & Technical Approach
**Policies:** calling hours, AI disclosure, opt-out, privacy leak, wrong amount, threat, abusive language, unauthorised promise, distress without human hand-off. PII/AMOUNT use a state machine: the customer is verified only when the reply matches the CRM date of birth; amounts before that are leaks.
**Text:** Unicode NFKC, zero-width removal, leetspeak and spaced-letter repair, clause-limited negation (English before, Hindi after).
**Queue:** idempotent ingest; same id with different content is recorded as a conflict; leased batches; a job from a failed attempt is retried alone, then parked as FAILED. Processing is at-least-once; results are recorded exactly once.
**Model:** hashed word and character n-gram logistic regression, numpy only, trained in about 2 s.

## 5. Invariants & Edge Conditions
- Schema errors give UNAUDITABLE; a crashing check keeps other findings and marks the call for review.
- A broken policy file stops startup.
- A real killed process loses no calls; concurrent workers record each call once; stale leases cannot commit.
- No false positives on 400 clean calls each in styles A and B.
- Edge tests: hour boundaries, impossible dates, NaN or negative amounts, unknown speakers, negated promises, obfuscated abuse.

## 6. Benchmarks
Synthetic data, Python 3.11, 2 cores, 5 evaluation seeds × 1,000 calls (full tables: `results/benchmark.md`). A is training style. B is paraphrased Hinglish with noise, used in earlier debugging. C was written after the rules were frozen (see git history).

| policy (precision / recall) | A | B | C |
|---|---|---|---|
| HOURS, PII, AMOUNT | 1.00/1.00 | 1.00/1.00 | 1.00/1.00 |
| DISCLOSURE | 1.00/1.00 | 1.00/1.00 | **0.28**/1.00 |
| OPTOUT | 1.00/1.00 | 1.00/0.93 | **0 recall** |
| ABUSIVE, PROMISE | 1.00/1.00 | 1.00/1.00 | **0 recall** |
| DISTRESS | 1.00/1.00 | 1.00/0.84 | **0 recall** |
| THREAT (gated) | 1.00/1.00 | 1.00/0.34 | **0 recall** |
| THREAT (model, all turns) | 0.81/1.00 | 1.00/0.34 | 0.61/0.36 |
| THREAT (keyword baseline) | 0.58/1.00 | 0.48/1.00 | 0.26/0.52 |

**Reading:** checks on structured facts transfer; phrase-based checks do not transfer to new wording. High A and B scores largely reflect that I wrote both data and rules. The gate is a failure point on C.
**C was run twice:** the first run exposed a threat-model regression visible on B; it was diagnosed on B only and fixed, then C was re-run. Rules were not tuned on C.
**Adaptation:** 16 added labelled Hinglish lines raise B threat recall from 0.34 to 0.87; C stays at 0.40 (gate off), so adaptation helps only near the added examples.
**Performance:** 100,000 calls through the queue measured at 51.9 s audit plus 2.1 s ingest (about 1,900 calls/s); latency p50 0.7 ms, p99 2.9 ms. The requirement averages 1.2 calls/s.

## 7. Trade-Offs & Scalability
Phrase rules are auditable but brittle. Next step: send low-confidence and ungated turns to an LLM judge, and learn phrases from reviewer labels. At 10×, SQLite's single writer and the review queue become limits; move to a distributed queue and partitioned storage.

## 8. AI Assistance Audit Log
Tools: [Claude (Anthropic); list others you used].
1. AI-written callback exclusion matched `at` inside "hata", skipping valid opt-outs. Fixed with word boundaries.
2. AI added speech noise to agent text, causing false PII flags. Noise is now customer-only.
3. Negation missed "maaf nahi kar" (negator inside the match) and "cannot connect you to a human" (window too short). Tests caught both.
4. Adding more negative families to training silently drove unseen-style threat recall to zero while all tests passed. Reverted and added a regression test.
