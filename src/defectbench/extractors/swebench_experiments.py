"""Reader for per-task outcomes in github.com/SWE-bench/experiments.

Not a defect source: it supplies task universes (Verified, Lite) and, per
leaderboard submission, the set of resolved tasks used for score linkage and
re-scoring.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO_URL = "https://github.com/SWE-bench/experiments"


def load_submissions(repo_dir: str | Path, split: str) -> dict[str, dict[str, list[str]]]:
    """Return {submission name: results.json content} for one split."""
    base = Path(repo_dir) / "evaluation" / split
    out: dict[str, dict[str, list[str]]] = {}
    for results in sorted(base.glob("*/results/results.json")):
        out[results.parent.parent.name] = json.loads(results.read_text(encoding="utf-8"))
    return out


def universe(submissions: dict[str, dict[str, list[str]]]) -> set[str]:
    """Union of every task id listed under any outcome of any submission."""
    ids: set[str] = set()
    for res in submissions.values():
        for v in res.values():
            if isinstance(v, list):
                ids.update(v)
    return ids


def resolved_sets(submissions: dict[str, dict[str, list[str]]]) -> dict[str, set[str]]:
    return {name: set(res.get("resolved", [])) for name, res in submissions.items()}
