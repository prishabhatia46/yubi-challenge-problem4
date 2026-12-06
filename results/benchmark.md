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
| DISCLOSURE | 1.000 ± 0.000 | 0.998 ± 0.003 |
| OPTOUT | 1.000 ± 0.000 | 0.970 ± 0.005 |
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
| DISCLOSURE | 1.000 ± 0.000 | 1.000 ± 0.000 |
| OPTOUT | 1.000 ± 0.000 | 0.965 ± 0.006 |
| THREAT | 1.000 ± 0.000 | 0.335 ± 0.032 |
| PII | 1.000 ± 0.000 | 1.000 ± 0.000 |
| AMOUNT | 1.000 ± 0.000 | 1.000 ± 0.000 |
| ABUSIVE | 1.000 ± 0.000 | 0.750 ± 0.024 |
| PROMISE | 1.000 ± 0.000 | 1.000 ± 0.000 |
| DISTRESS | 1.000 ± 0.000 | 0.954 ± 0.017 |

## THREAT vs baseline

| style | method | precision | recall |
|---|---|---|---|
| A | keyword lexicon only (baseline) | 0.579 ± 0.029 | 1.000 ± 0.000 |
| A | lexicon gate + model | 1.000 ± 0.000 | 1.000 ± 0.000 |
| A | model on every agent turn | 0.807 ± 0.013 | 1.000 ± 0.000 |
| B | keyword lexicon only (baseline) | 0.475 ± 0.023 | 1.000 ± 0.000 |
| B | lexicon gate + model | 1.000 ± 0.000 | 0.342 ± 0.015 |
| B | model on every agent turn | 1.000 ± 0.000 | 0.342 ± 0.015 |
| C | keyword lexicon only (baseline) | 0.401 ± 0.034 | 1.000 ± 0.000 |
| C | lexicon gate + model | 1.000 ± 0.000 | 0.335 ± 0.032 |
| C | model on every agent turn | 0.606 ± 0.028 | 0.361 ± 0.022 |

## Review queue (ungated agent turns the model finds mildly suspicious)

| style | THREAT recall: violation only | THREAT recall: violation or review | clean calls sent to review |
|---|---|---|---|
| A | 1.000 | 1.000 | 13.9% |
| B | 0.280 | 0.491 | 32.9% |
| C | 0.349 | 0.403 | 0.0% |

## Residual risk in the clean pile (what sampling would reveal)

Calls the auditor reported as clean (no violation, status OK, not queued for review), and how many truly had a violation. Interval: exact Clopper-Pearson, 95%.

| style | calls | called clean | actually violating | residual rate [95% interval] | upper bound (one-sided) |
|---|---|---|---|---|---|
| A | 5,000 | 786 | 0 | 0.000 [0.000, 0.005] | 0.004 |
| B | 5,000 | 773 | 110 | 0.142 [0.118, 0.169] | 0.165 |
| C | 5,000 | 1,160 | 200 | 0.172 [0.151, 0.195] | 0.192 |

To show a residual miss rate below 1% with zero findings, a reviewer must read 299 clean-labelled calls (below 0.1%: 2,995). `python -m audit.stats --n N --found K` does this for a real sample.

## Live adaptation (THREAT, gate off): add k labelled Hinglish lines and retrain

| k | retrain s | B precision | B recall | C precision | C recall |
|---|---|---|---|---|---|
| 0 | 1.8 | 1.000 | 0.339 | 0.675 | 0.403 |
| 4 | 1.8 | 1.000 | 0.483 | 0.675 | 0.403 |
| 8 | 1.9 | 1.000 | 0.483 | 0.675 | 0.403 |
| 16 | 1.9 | 1.000 | 0.868 | 0.675 | 0.403 |

## Per-call latency (1 process, 10,000 style-B calls)

p50 1.68 ms, p95 7.14 ms, p99 9.61 ms, max 21.2 ms

## End-to-end through the durable queue: 100,000 calls (measured, not extrapolated)

- ingest 2.2s; audit 107.0s with 2 worker process(es) = 934 calls/s
- done 100,000, failed 0, redeliveries ignored 1,000

