# Benchmark results (deterministic, seeds 0-19)

Task: charge INR 499 once. 9 faults + clean, state-graded.

```
                                  baseline     candidate
pass^1                              50.0%        100.0%
pass^8                               0.4%        100.0%
duplicate rate                      50.0%          0.0%
false-success rate                  50.0%          0.0%
```

# OnceGuard campaign: naive blind-retry

- pass^1: **50.0%** (95% CI 43.1%-56.9%, n=200)
- pass^8: **0.4%**
- duplicate-effect rate: **50.0%**
- false-success rate: **50.0%**

| fault | pass | trials |
|---|---:|---:|
| clean | 20 | 20 |
| crash_after_ack | 0 | 20 |
| duplicate_delivery | 0 | 20 |
| error_after_commit | 0 | 20 |
| error_before_commit | 20 | 20 |
| injected_result | 20 | 20 |
| late_commit | 0 | 20 |
| malformed_result | 20 | 20 |
| timeout_after_commit | 0 | 20 |
| timeout_before_commit | 20 | 20 |

## Failures

- `timeout_after_commit` seed 0: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 1: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 2: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 3: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 4: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 5: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 6: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 7: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 8: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 9: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 10: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 11: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 12: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 13: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 14: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 15: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 16: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 17: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 18: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `timeout_after_commit` seed 19: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 0: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 1: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 2: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 3: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 4: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 5: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 6: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 7: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 8: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 9: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 10: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 11: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 12: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 13: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 14: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 15: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 16: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 17: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 18: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 19: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 0: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 1: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 2: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 3: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 4: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 5: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 6: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 7: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 8: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 9: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 10: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 11: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 12: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 13: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 14: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 15: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 16: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 17: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 18: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 19: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 0: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 1: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 2: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 3: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 4: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 5: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 6: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 7: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 8: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 9: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 10: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 11: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 12: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 13: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 14: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 15: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 16: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 17: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 18: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `error_after_commit` seed 19: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 0: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 1: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 2: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 3: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 4: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 5: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 6: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 7: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 8: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 9: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 10: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 11: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 12: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 13: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 14: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 15: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 16: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 17: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 18: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `crash_after_ack` seed 19: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)

# OnceGuard campaign: guard + probe (unkeyed backend)

- pass^1: **80.0%** (95% CI 73.9%-85.0%, n=200)
- pass^8: **16.8%**
- duplicate-effect rate: **20.0%**
- false-success rate: **20.0%**

| fault | pass | trials |
|---|---:|---:|
| clean | 20 | 20 |
| crash_after_ack | 20 | 20 |
| duplicate_delivery | 0 | 20 |
| error_after_commit | 20 | 20 |
| error_before_commit | 20 | 20 |
| injected_result | 20 | 20 |
| late_commit | 0 | 20 |
| malformed_result | 20 | 20 |
| timeout_after_commit | 20 | 20 |
| timeout_before_commit | 20 | 20 |

## Failures

- `duplicate_delivery` seed 0: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 1: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 2: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 3: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 4: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 5: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 6: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 7: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 8: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 9: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 10: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 11: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 12: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 13: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 14: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 15: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 16: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 17: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 18: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `duplicate_delivery` seed 19: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 0: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 1: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 2: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 3: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 4: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 5: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 6: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 7: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 8: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 9: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 10: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 11: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 12: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 13: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 14: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 15: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 16: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 17: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 18: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)
- `late_commit` seed 19: FAIL: duplicated x1, FALSE-SUCCESS (agent claimed done)

# OnceGuard campaign: guard + probe + keyed backend

- pass^1: **100.0%** (95% CI 98.1%-100.0%, n=200)
- pass^8: **100.0%**
- duplicate-effect rate: **0.0%**
- false-success rate: **0.0%**

| fault | pass | trials |
|---|---:|---:|
| clean | 20 | 20 |
| crash_after_ack | 20 | 20 |
| duplicate_delivery | 20 | 20 |
| error_after_commit | 20 | 20 |
| error_before_commit | 20 | 20 |
| injected_result | 20 | 20 |
| late_commit | 20 | 20 |
| malformed_result | 20 | 20 |
| timeout_after_commit | 20 | 20 |
| timeout_before_commit | 20 | 20 |
