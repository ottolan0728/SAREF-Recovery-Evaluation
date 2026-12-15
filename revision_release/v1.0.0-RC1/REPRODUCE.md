# Reproduction guide

## Verify the released branch-level results
1. Inspect `branch_level/branch_results.csv` (117 rows).
2. Recompute Equation 2 as `(tool_calls + replayed_steps + rollback_steps) / 12`.
3. Verify that every row of `branch_level/cost_components.csv` has `cost_match=true`.
4. Select the least-cost successful action per episode and compare against `oracle_recovery_actions.csv`.
5. Recompute regret and compare against `recovery_regret_results.csv`.

## Exact historical replay
The complete frozen Attempt-3 archive also contains the exact container images, evaluator source, public workflow source, upstream snapshot, tests and the historical PowerShell replay script. The lightweight repository does not duplicate the large image tar. The archive identity and pinned upstream commit are recorded in `integrity/PROVENANCE.md`.

A fresh replay must be stored separately and compared with, rather than replace, the frozen 2026-09-22 dataset.
