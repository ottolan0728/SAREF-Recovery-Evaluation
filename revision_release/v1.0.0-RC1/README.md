# SAREF Recovery Evaluation — Reproducibility Release v1.0.0-RC1

This release candidate supports the major revision of **State-Aware Recovery Evaluation for Tool-Using Artificial Intelligence Agents: Matched Failure States and Minimum Effective Intervention**.

## Included
- 117 frozen branch-level recovery records across 39 failure episodes
- episode and prefix-snapshot registries
- Equation 2 intervention-cost components
- oracle, regret, propagation and recovery-matrix records

## Integrity boundary
The original 2026-09-22 experiment remains frozen. No branch row was inferred from aggregate results. The derived `cost_components.csv` recomputes `(tool_calls + replayed_steps + rollback_steps) / 12` directly from the frozen branch table.

## Historical archive
- file: `RELIABLE_AGENT_R1A_ATTEMPT3_AUDIT_PACKAGE_20260922.zip`
- bytes: `328874561`
- SHA256: `865f24b3559f964c6be05cf15acdcb677aadcfa5a31fe8eba5539a7c9c1bdfe8`

The archive identity was re-verified during the 2026-12 major revision.

RC1 is being completed on this revision branch before merge to main.
