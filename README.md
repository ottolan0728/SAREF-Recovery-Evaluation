# SAREF-Recovery-Evaluation

Reproducibility repository for:

**State-Aware Recovery Evaluation for Tool-Using Artificial Intelligence Agents: Matched Failure States and Minimum Effective Intervention**

Author: Chun-Jan Tseng  
Affiliation: Department of Data Science, Soochow University, Taipei, Taiwan  
ORCID: https://orcid.org/0000-0003-1611-4259

## Purpose

This repository contains redistributable evidence supporting the SAREF study. The public material now includes the branch-level recovery records used in the manuscript, together with cost components, episode/snapshot registries, diagnostic re-analyses, validator/source code, provenance, and lightweight verification instructions. Large container-image archives and upstream InterCode assets are not duplicated.

## Major-revision reproducibility release

The reviewer-facing release is available at:

`revision_release/v1.0.0-RC1/`

It contains:

- **117 frozen branch-level recovery records** from 39 failure episodes
- raw Equation 2 components: `tool_calls`, `replayed_steps`, and `rollback_steps`
- episode, prefix-snapshot, oracle, regret, propagation, and recovery-cost records
- checker-control, task, and failure-injection metadata
- diagnostic component-weight sensitivity and downstream-consequence audits
- strict checker, evaluator runtime, recovery execution, checker-gate, and independent-audit source
- environment and reproduction documentation
- a lightweight `verify_release.py` verifier
- a worked contamination/recovery example

Historical Attempt-3 archive:

`RELIABLE_AGENT_R1A_ATTEMPT3_AUDIT_PACKAGE_20260922.zip`

- bytes: `328874561`
- SHA256: `865f24b3559f964c6be05cf15acdcb677aadcfa5a31fe8eba5539a7c9c1bdfe8`

The archive identity was re-verified during the December 2026 major revision.

## Earlier derived summaries

### derived_data
- `condition_level_results.csv`
- `fixed_strategy_summary.csv`
- `propagation_summary.csv`
- `action_set_ablation.csv`
- `leave_one_failure_class_out.csv`

### metadata
- `failure_recovery_taxonomy.csv`
- `task_registry_summary.csv`

### integrity
- `CLAIM_BOUNDARY.md`
- `R1A_CLOSURE_REPORT.md`
- `R1A_CLOSURE_MANIFEST.json`
- `audit_archive_hashes.csv`

### documentation
- `REPRODUCIBILITY_SCOPE.md`
- `MANUSCRIPT_ARTIFACT_MAP.md`

## Benchmark dependency

The study uses the public InterCode benchmark:
https://github.com/princeton-nlp/intercode

InterCode assets are not duplicated here when redistribution is restricted by upstream terms. Users should obtain the benchmark from its official repository and follow its licensing and setup instructions.

## Scientific boundary

The frozen study uses 13 retained InterCode Bash tasks, 39 controlled failure episodes, and 117 matched recovery branches. The benchmark is a deterministic, shallow workflow scaffold with synthetic failures and available checkpoints. The release supports audit and reproduction of the reported controlled comparisons; it does not establish the prevalence of these failures in deployed AI-agent systems.

## Funding

This research was sponsored by the National Science and Technology Council (NSTC), Taiwan, under grant number NSTC 115-2222-E-031-002.

## Acknowledgment

The author acknowledges the National Center for High-Performance Computing for providing computational resources and facilities used in this research.
