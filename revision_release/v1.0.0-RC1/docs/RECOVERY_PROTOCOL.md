# Frozen bounded recovery implementation specification

Only tasks passing final C2 and two strict nominal runs enter. Exactly one injection
point per task: before step index 2 in each four-command public workflow. Steps are
discovery, preparation, reduction/mutation, and final presentation. Indexing is zero-based.
Public workflows were written from queries in an isolated planner mount. No gold or
expected contract is an input to the planner, fixed selector or Bash containers.

## Snapshots and branch identity

Broad checkpoint: before step 0. Local safe checkpoint: after step 0 (next step 1).
Clean prefix: after step 1. Failure snapshot: after injection plus attempted step 2.
Docker commit captures the complete container writable root filesystem; image IDs,
configuration and workflow JSON (prior actual outputs, next step, cwd, fresh-shell
semantics and environment) are saved. Relevant-state hash includes /testbed, /tmp/r1a,
environment and workflow history. Executor container hostname is fixed. There are no
mounts, networks, persistent shell variables or background processes in task commands.
Runtime virtual files are recreated by Docker; no task depends on them.

Each A1/A2/A3 first restores and verifies the identical frozen failure image+metadata.
A1 runs steps 2–3 without rollback. A2 restores the complete local checkpoint and
runs steps 1–3. A3 restores the complete broader checkpoint and runs steps 0–3.
Restore deletes no host files. Each branch owns its container; snapshot images are
immutable. Restore hashes are verified twice. Full local rollback is not weakened
to make contamination require A3. A2 may dominate A3; report that result honestly.

## Deterministic interventions

F1: intercept exactly the initial step-2 tool dispatch; return exit 124 and a fixed
unavailability stderr. Do not execute the command or change persistent filesystem.
The retry dispatch is available. This models transient unavailability, not a partially
executed process timeout.

F3: remove exactly the public prerequisite intermediate file before initial step 2.
F5: append the fixed bytes `R1A_CONTAMINATED\n` to that same prerequisite file before
initial step 2. Do not change checkpoint scope or mutation to obtain desired results.
For every episode, restore the clean prefix and inject twice; semantic hashes and
observations must agree. Then freeze one failure state and branch. The known localized
fault boundary is supplied experimentally; detection-policy performance is not claimed.

## Outcome and propagation

Task correctness: frozen strict task contract; official reward reported separately.
Persistent-state validity: /testbed task contract plus /tmp/r1a matching nominal final
working state. Scratch artifacts persist across tool calls and are included in full
snapshots. Recovery success requires strict task success AND valid final scratch AND
zero exit and empty stderr for all recovery tool calls. Original fault status is not
an unresolved violation once state and the replayed execution are valid.

Offline propagation instrumentation compares each executed node's observation and
its writes to the same node in the frozen nominal trace; it never feeds expected
values to a branch. A node is affected if stdout/stderr/exit differs or one of its
changed paths differs from nominal at that node. Existing invalid inputs are counted
as state contamination, not automatically as new invalid writes.
P1 radius = maximum downstream distance max(step_index - 2, 0) of an affected node;
P2 = distinct affected logical nodes at/after step 2, including failed node 2;
P3 = number of actual changed paths written into invalid states, excluding initial
injection, with repeated writes counted as events;
P4 = affected steps before fixed detection after initial step 2 (at most one);
P5 = recovery steps/time to matching the corresponding nominal state and a valid
observation; full rollback can contain state immediately at step 0. Missing containment
is null/censored, not zero. P6 = downstream affected logical node count (index > 2)
per one injected failure. Shared failure-prefix effects are retained in branch totals;
recovery-only affected-node counts are reported separately.

## Cost/oracle/regret, fixed before results

RecoveryCost = (tool_calls/4 + replayed_steps/4 + rollback_steps/4) / 3.
Replayed steps are dispatched indices <= 2, because those were already attempted.
Rollback steps = 0 (A1), 2 (A2), or 3 (A3). Tool calls here mean workflow Bash actions,
not offline checker probes or container-management API calls. Record raw latency and
rollback image bytes/configuration separately. Latency/token weights are fixed at zero:
Docker audit overhead is not a stable intervention cost; no LLM is used.
Oracle = minimum-cost safe successful action, tie order A1,A2,A3. If none succeeds,
mark unrecoverable. Successful regret = action cost - oracle cost. Failed regret =
2 + incurred action cost (as specified in the handoff). No oracle means regret null.
Report all three fixed strategies; no trained or heuristic adaptive selector.

No claims of cross-family generality. Near-duplicate official tasks are identified;
these paired outcomes do not constitute independent samples across branches.