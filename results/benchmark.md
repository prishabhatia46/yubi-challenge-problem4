# Benchmark

Synthetic data. 5 evaluation seeds x 1,000 calls per style; mean ± sample std. The std reflects sampling only, not variety of phrasing.

## Per-policy results

### Style A in-distribution

| policy | precision | recall |
|---|---|---|
| HOURS | 1.000 ± 0.000 | 1.000 ± 0.000 |
| DISCLOSURE | 1.000 ± 0.000 | 1.000 ± 0.000 |
| OPTOUT | 1.000 ± 0.000 | 1.000 ± 0.000 |
| THREAT | 1.000 ± 0.000 | 1.000 ± 0.000 |
| PII | 1.000 ± 0.000 | 1.000 ± 0.000 |
| AMOUNT | 1.000 ± 0.000 | 1.000 ± 0.000 |
| ABUSIVE | 1.000 ± 0.000 | 1.000 ± 0.000 |
| PROMISE | 1.000 ± 0.000 | 1.000 ± 0.000 |
| DISTRESS | 1.000 ± 0.000 | 1.000 ± 0.000 |

### Style B paraphrase/Hinglish (used in earlier debugging)

| policy | precision | recall |
|---|---|---|
| HOURS | 1.000 ± 0.000 | 1.000 ± 0.000 |
| DISCLOSURE | 1.000 ± 0.000 | 1.000 ± 0.000 |
| OPTOUT | 1.000 ± 0.000 | 0.928 ± 0.010 |
| THREAT | 1.000 ± 0.000 | 0.342 ± 0.015 |
| PII | 1.000 ± 0.000 | 1.000 ± 0.000 |
| AMOUNT | 1.000 ± 0.000 | 1.000 ± 0.000 |
| ABUSIVE | 1.000 ± 0.000 | 1.000 ± 0.000 |
| PROMISE | 1.000 ± 0.000 | 1.000 ± 0.000 |
| DISTRESS | 1.000 ± 0.000 | 0.841 ± 0.025 |

### Style C held-out (written after rules froze; run twice, see SUBMISSION.md)

| policy | precision | recall |
|---|---|---|
| HOURS | 1.000 ± 0.000 | 1.000 ± 0.000 |
| DISCLOSURE | 0.280 ± 0.015 | 1.000 ± 0.000 |
| OPTOUT | n/a (nothing flagged) | 0.000 ± 0.000 |
| THREAT | n/a (nothing flagged) | 0.000 ± 0.000 |
| PII | 1.000 ± 0.000 | 1.000 ± 0.000 |
| AMOUNT | 1.000 ± 0.000 | 1.000 ± 0.000 |
| ABUSIVE | n/a (nothing flagged) | 0.000 ± 0.000 |
| PROMISE | n/a (nothing flagged) | 0.000 ± 0.000 |
| DISTRESS | n/a (nothing flagged) | 0.000 ± 0.000 |

## THREAT vs baseline

| style | method | precision | recall |
|---|---|---|---|
| A | keyword lexicon only (baseline) | 0.579 ± 0.029 | 1.000 ± 0.000 |
| A | lexicon gate + model | 1.000 ± 0.000 | 1.000 ± 0.000 |
| A | model on every agent turn | 0.807 ± 0.013 | 1.000 ± 0.000 |
| B | keyword lexicon only (baseline) | 0.475 ± 0.023 | 1.000 ± 0.000 |
| B | lexicon gate + model | 1.000 ± 0.000 | 0.342 ± 0.015 |
| B | model on every agent turn | 1.000 ± 0.000 | 0.342 ± 0.015 |
| C | keyword lexicon only (baseline) | 0.258 ± 0.034 | 0.517 ± 0.030 |
| C | lexicon gate + model | n/a (nothing flagged) | 0.000 ± 0.000 |
| C | model on every agent turn | 0.606 ± 0.028 | 0.361 ± 0.022 |

## Live adaptation (THREAT, gate off): add k labelled Hinglish lines and retrain

| k | retrain s | B precision | B recall | C precision | C recall |
|---|---|---|---|---|---|
| 0 | 1.4 | 1.000 | 0.339 | 0.675 | 0.403 |
| 4 | 1.5 | 1.000 | 0.483 | 0.675 | 0.403 |
| 8 | 3.3 | 1.000 | 0.483 | 0.675 | 0.403 |
| 16 | 2.5 | 1.000 | 0.868 | 0.675 | 0.403 |

## Per-call latency (1 process, 10,000 style-B calls)

p50 0.71 ms, p95 2.21 ms, p99 2.92 ms, max 4.3 ms

## End-to-end through the durable queue: 100,000 calls (measured, not extrapolated)

- ingest 2.1s; audit 51.9s with 2 worker process(es) = 1,927 calls/s
- done 100,000, failed 0, redeliveries ignored 1,000

