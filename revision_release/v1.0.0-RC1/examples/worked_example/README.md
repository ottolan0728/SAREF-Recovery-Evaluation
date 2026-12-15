# Worked recovery example: fs1-0-F5-p2

This example is copied from the frozen 2026-09-22 Attempt-3 records. No branch outcome was regenerated.

- Failure class: persistent-state contamination (F5)
- Injection point: workflow step 2
- Frozen failure snapshot: `t0-f5-failure`
- Pre-recovery hash: `dc1ada685fc67810941e41be3188db7b9280092992137e60c613660d7f9ee127`
- Injection hash: `8f9dd63055158eee8f6ae2ebb664c985eadf13c5a9158a5120e0a538affa0597`

| Action | Task correct | State valid | Execution valid | Recovery | Tool calls | Replayed | Rollback | Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Retry (A1) | Yes | No | Yes | No | 2 | 1 | 0 | 0.250 |
| Local replay (A2) | Yes | Yes | Yes | Yes | 3 | 2 | 2 | 0.583 |
| Suffix restart (A3) | Yes | Yes | Yes | Yes | 4 | 3 | 3 | 0.833 |

Retry therefore completes the requested task but fails the persistent-state contract. Local replay is the minimum-cost successful recovery. Suffix restart also succeeds but uses broader intervention.

Source rows are in `../../branch_level/branch_results.csv`.
