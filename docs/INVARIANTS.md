# Named invariants

Properties that must hold for every input, not just the examples I thought of. Each has example tests
(`tests/test_invariants.py`) and, where it is a property of all inputs, randomised tests (`tests/test_properties.py`, Hypothesis).

| id | name | statement |
|---|---|---|
| I1 | Fail-closed | A call that cannot be fully audited is never reported clean: status is not OK, or a check error is recorded, and the report is flagged. Garbage input never crashes the auditor. |
| I2 | Determinism | The same call gives the same report, in any order and any batch size. Auditing never mutates its input. |
| I3 | Exactly-once result | Each call id has exactly one recorded result, despite redelivery, worker crashes, concurrent workers and expired leases. |
| I4 | Verify before disclose | An amount spoken before the customer is verified is always a PII violation. A third party never verifies. After a correct date of birth, the allowed amounts are never flagged. |
| I5 | Policy integrity | A broken policy file never loads; a valid edit changes behaviour; policies live in `policy.toml`, not in code. |
| I6 | Check independence | One check cannot change or hide another: moving only the call time changes only HOURS; a crashing check leaves the other findings in place. |
| I7 | Evidence soundness | Every violation that carries evidence points at a real turn spoken by the party the policy is about. |

Statistical companion (`src/audit/stats.py`): a human reads `n` calls the auditor called clean and finds `k`
violations; the exact Clopper-Pearson bound gives the largest residual miss rate consistent with that.
Zero found in 299 calls shows a miss rate under 1% at 95% confidence.
