"""Extractor for SciCode-Verified (github.com/flyingwagner/scicode-verified, Apache 2.0).

Reads ``analysis/defects.json``, the release taxonomy of corrections made to the
SciCode test benchmark. Benchmark text (the before/after excerpts and the
rationale that quotes them) is not copied into DefectBench records.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..schema import DefectRecord

SOURCE = "scicode-verified"
REPO_URL = "https://github.com/flyingwagner/scicode-verified"
DEFECTS_FILE = "analysis/defects.json"

DIRECTION_MAP = {
    "too-strict/wrong": "rejects_valid",
    "leaky/too-easy": "accepts_invalid",
    "neutral-cleanup": "neutral",
}

_GT = re.compile(r"\btarget|\bgold", re.I)
_EVAL = re.compile(r"test_cases|general_tests", re.I)
_STEP = re.compile(r"(?<!\w)(\d+)\.(\d+)(?!\w)")


def artifacts_of(fields: list[str]) -> list[str]:
    """Map the source's field names to DefectBench artifact kinds."""
    kinds: list[str] = []
    for f in fields:
        if _GT.search(f):
            k = "ground_truth"
        elif _EVAL.search(f):
            k = "evaluator"
        else:
            k = "instruction"
        if k not in kinds:
            kinds.append(k)
    return kinds


def classify(seed_category: int, artifacts: list[str]) -> tuple[str, str | None]:
    """Rule-based unified class (rule-v0).

    The two seed categories that name a grading mechanism map directly. Other
    records take the class of the artifact they touch, with ground truth first,
    then instruction, then evaluator. This is a heuristic first pass; the plan
    calls for an LLM-proposed, human-checked mapping to replace it.
    """
    if seed_category == 4:
        return "evaluation", "EVAL-STOCHASTIC"
    if seed_category == 6:
        return "evaluation", "EVAL-TOLERANCE"
    if "ground_truth" in artifacts:
        return "ground_truth", None
    if "instruction" in artifacts:
        return "instruction", None
    return "evaluation", None


def step_ids(problem_id: str, step: str, fields: list[str]) -> list[str]:
    """Every ``P.S`` step id of this problem named in the step or field text."""
    found: list[str] = []
    for text in [step, *fields]:
        for p, s in _STEP.findall(text):
            sid = f"{p}.{s}"
            if p == str(problem_id) and sid not in found:
                found.append(sid)
    return found


def extract(repo_dir: str | Path, commit: str = "unknown") -> list[DefectRecord]:
    repo_dir = Path(repo_dir)
    payload = json.loads((repo_dir / DEFECTS_FILE).read_text(encoding="utf-8"))
    manifest_path = repo_dir / "scicode_verified" / "manifest.json"
    fixed_version = "unknown"
    if manifest_path.exists():
        fixed_version = json.loads(manifest_path.read_text(encoding="utf-8")).get("version", "unknown")

    records: list[DefectRecord] = []
    for d in payload["defects"]:
        pid = str(d["problem_id"])
        fields = list(d.get("fields_involved", []))
        arts = artifacts_of(fields)
        cls, sub = classify(int(d.get("seed_category", -1)), arts)
        direction = DIRECTION_MAP.get(d.get("direction", ""), "unknown")
        rec = DefectRecord(
            defect_id=f"scicode:{pid}:{d['defect_id']}",
            benchmark="SciCode",
            benchmark_version="test set before SciCode-Verified corrections",
            task_id=pid,
            subtask_ids=step_ids(pid, str(d.get("step", "")), fields),
            subsets=["test"],
            artifacts=arts,
            location=fields,
            defect_class=cls,
            defect_subclass=sub,
            direction=direction,
            evidence_tier="E3",
            evidence_refs=[f"{REPO_URL}/blob/{commit}/{DEFECTS_FILE}#{d['defect_id']}"],
            fix=f"SciCode-Verified {fixed_version} ({REPO_URL} @ {commit})",
            description=(
                f"SciCode problem {pid}: defect in {', '.join(arts)} "
                f"({direction.replace('_', ' ')}), corrected in SciCode-Verified {fixed_version}."
            ),
            provenance={
                "source": SOURCE,
                "source_id": d["defect_id"],
                "source_license": "Apache-2.0",
                "source_labels": {
                    "seed_category": d.get("seed_category"),
                    "seed_category_name": d.get("seed_category_name"),
                    "subcategory": d.get("subcategory"),
                    "direction": d.get("direction"),
                    "confidence": d.get("confidence"),
                    "record_source": d.get("source"),
                    "ledger_round": d.get("ledger_round"),
                },
                "source_action": d.get("action"),
            },
        )
        records.append(rec.validate())
    return records
