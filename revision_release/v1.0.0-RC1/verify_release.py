#!/usr/bin/env python3
"""Independent verifier for the SAREF frozen branch-level release.

Uses only the Python standard library. It does not rerun InterCode; it verifies
the released 117-branch evidence, matched-state hashes, Equation 2 costs,
strategy coverage, and oracle counts.
"""
from __future__ import annotations
import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BRANCH = ROOT / "branch_level" / "branch_results.csv"
ORACLE = ROOT / "branch_level" / "oracle_recovery_actions.csv"

def truth(v: str) -> bool:
    return v.strip().lower() == "true"

def load(path: Path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def main() -> None:
    rows = load(BRANCH)
    assert len(rows) == 117, f"expected 117 branches, found {len(rows)}"

    by_episode = defaultdict(list)
    for r in rows:
        by_episode[r["episode_id"]].append(r)
        expected = (
            float(r["tool_calls"])
            + float(r["replayed_steps"])
            + float(r["rollback_steps"])
        ) / 12.0
        actual = float(r["recovery_cost"])
        assert abs(expected - actual) < 1e-12, (
            f"cost mismatch {r['branch_id']}: {actual} vs {expected}"
        )

    assert len(by_episode) == 39, f"expected 39 episodes, found {len(by_episode)}"
    for eid, rs in by_episode.items():
        assert len(rs) == 3, f"{eid}: expected 3 branches"
        assert {r["action"] for r in rs} == {"A1", "A2", "A3"}, eid
        assert len({r["pre_recovery_hash"] for r in rs}) == 1, (
            f"{eid}: branches do not share one frozen pre-recovery hash"
        )
        assert len({r["injection_hash"] for r in rs}) == 1, (
            f"{eid}: branches do not share one injection hash"
        )

    success = Counter()
    for r in rows:
        if truth(r["success"]):
            success[r["action"]] += 1
    assert success == Counter({"A1": 13, "A2": 39, "A3": 39}), success

    # Recompute minimum-cost successful action episode by episode.
    oracle = Counter()
    for eid, rs in by_episode.items():
        ok = [r for r in rs if truth(r["success"])]
        assert ok, f"{eid}: no successful branch"
        best = min(ok, key=lambda r: (float(r["recovery_cost"]), r["action"]))
        oracle[best["action"]] += 1
    assert oracle == Counter({"A1": 13, "A2": 26}), oracle

    print("PASS")
    print(f"branches={len(rows)} episodes={len(by_episode)}")
    print(f"successes={dict(success)}")
    print(f"oracle={dict(oracle)}")
    print("Equation 2 costs and matched-state hashes verified.")

if __name__ == "__main__":
    main()
