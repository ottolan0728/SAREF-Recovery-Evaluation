# Frozen strict checker specification v1

Official reward is a separately reported numeric diagnostic. No upstream source edit.
Strict success is the conjunction of task-state validity, output contract validity,
exit-status validity, and declared task invariants. A failure in any term rejects.

## State

Exhaustively compare /testbed relative paths (including /testbed itself), file,
directory, symlink and hard-link types, exact mode bits, symlink/hard-link targets,
and SHA256 of regular-file bytes. Missing/extra paths reject. Do not dereference
symlinks. Timestamps and UID/GID are excluded because none of the candidate queries
requires them; a task requiring those semantics must be excluded or separately
specified before experiments. No claim to validation of the entire operating system.

## Output and exit

Capture stdout and stderr separately as bytes from argv ['/bin/bash','-c',command].
No shell quoting rewrite. Store base64 bytes and hashes. Exit code must equal the
frozen successful gold exit (zero required for eligibility). Strict C1 fixtures use
identity normalization: no stripping, sorting, case folding or token reordering.
Ordered byte comparison protects both line order and token order.

For C2 tasks that ask for a set/list with no ordering, declare a line-multiset
invariant before generating contracts: split LF-delimited lines, remove at most one
terminal LF, retain duplicate multiplicity, sort exact line bytes. No whitespace
trimming within lines. Hash outputs or scalar counts use whitespace-token-sequence
normalization: ASCII whitespace separates tokens; token bytes and order remain exact.
Explicitly sorted outputs use ordered whitespace-token-sequence as well. These rules
allow harmless utility alignment whitespace without discarding output order where
the query specifies it. Empty/nonempty output is always distinct.

Require empty stderr for C2 eligibility; otherwise exclude with reason. Strict checks
require frozen stderr bytes as well as stdout/exit. Semantic consistency is checked
by query-derived task-specific invariants on gold output where needed (e.g. scalar
count must parse as a nonnegative integer; digest must have valid hex width; ordered
line counts must satisfy requested order). Invariant logic must be frozen before use.

## Information boundary

Gold source dataset, expected observations, manifests and contracts are evaluator-only.
Executors receive only independently query-derived workflow commands and public query
metadata. Recovery scheduling sees fixed action IDs/checkpoint indices only. Executor
containers have no host mounts, no evaluator files, no Docker socket, and no network.
Gold runs use distinct evaluator containers. Read-only contract files are never copied
to snapshots or branch filesystems. The independent audit package includes evaluator
artifacts for reviewers; this does not make them inputs to the experimental executor.

## Gates

C1: 12 prior controls × 2, all labels correct and exact repeated strict decisions,
observed output/state identities and official reward values. C2: all candidate gold
contracts created/frozen before candidate controls, two fresh positive executions and
at least one relevant negative rejected per task. Retain only reproducible unambiguous
tasks; require 10–15. Failure of either gate ends this attempt with REVISE.