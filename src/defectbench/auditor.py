"""Helpers for the single-prompt auditor baseline (task T1 on SWE-bench).

The model call itself lives in the Colab notebook, because it needs an API key
or a GPU. Everything here is pure Python so it can be unit-tested.
"""
from __future__ import annotations

import json
import random
import re

from .score import detection_metrics

PROMPT = """You are auditing one task of the SWE-bench benchmark. Your job is to decide whether the task's
evaluation is defective, not to solve the task.

A task is defective when its tests would accept a patch that does not correctly resolve the issue
(tests too weak), would reject a correct patch (tests too narrow or tied to one implementation),
or when the issue text does not give enough information to know what a correct patch is.

## Repository
{repo}

## Issue text
{problem_statement}

## Reference patch
{patch}

## Test patch
{test_patch}

## Tests that must go from failing to passing
{fail_to_pass}

Answer with one JSON object and nothing else:
{{"defective": true or false, "defect_class": "evaluation" | "instruction" | "ground_truth" | "environment" | "none", "reason": "<one sentence>"}}"""

FIELDS = ("problem_statement", "patch", "test_patch", "fail_to_pass")


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    half = max(limit // 2 - 20, 0)
    return text[:half] + "\n[... truncated ...]\n" + text[-half:]


def build_prompt(task: dict, max_chars: int = 24000) -> str:
    """Fill the audit prompt from a SWE-bench row, clipping long fields evenly."""
    f2p = task.get("FAIL_TO_PASS", task.get("fail_to_pass", ""))
    if not isinstance(f2p, str):
        f2p = json.dumps(f2p)
    values = {
        "problem_statement": str(task.get("problem_statement", "")),
        "patch": str(task.get("patch", "")),
        "test_patch": str(task.get("test_patch", "")),
        "fail_to_pass": f2p,
    }
    per_field = max_chars // len(FIELDS)
    values = {k: _clip(v, per_field) for k, v in values.items()}
    return PROMPT.format(repo=task.get("repo", ""), **values)


_JSON = re.compile(r"\{.*?\}", re.S)
_BOOL = re.compile(r'"?defective"?\s*[:=]\s*"?(true|false)', re.I)


def parse_verdict(text: str) -> dict | None:
    """Pull the verdict out of a model reply. Returns None when none is found."""
    for m in _JSON.finditer(text or ""):
        try:
            obj = json.loads(m.group(0))
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("defective"), bool):
            return {"defective": obj["defective"], "defect_class": obj.get("defect_class"), "reason": obj.get("reason")}
    m = _BOOL.search(text or "")
    if m:
        return {"defective": m.group(1).lower() == "true", "defect_class": None, "reason": None}
    return None


def sample_tasks(positives: set[str], negatives: set[str], n_negatives: int, seed: int = 0) -> list[str]:
    """All gold positives plus a seeded random sample of clean tasks, shuffled."""
    rng = random.Random(seed)
    neg = rng.sample(sorted(negatives), min(n_negatives, len(negatives)))
    tasks = sorted(positives) + neg
    rng.shuffle(tasks)
    return tasks


def bootstrap_ci(positives: set[str], negatives: set[str], predicted: set[str], n: int = 2000, seed: int = 0,
                 level: float = 0.95) -> dict:
    """Percentile bootstrap over tasks for precision, recall and F1."""
    rng = random.Random(seed)
    tasks = [(t, True) for t in sorted(positives)] + [(t, False) for t in sorted(negatives)]
    samples: dict[str, list[float]] = {"precision": [], "recall": [], "f1": []}
    for _ in range(n):
        draw = [tasks[rng.randrange(len(tasks))] for _ in tasks]
        tp = sum(1 for t, pos in draw if pos and t in predicted)
        fp = sum(1 for t, pos in draw if not pos and t in predicted)
        fn = sum(1 for t, pos in draw if pos and t not in predicted)
        p = tp / (tp + fp) if tp + fp else None
        r = tp / (tp + fn) if tp + fn else None
        f = 2 * p * r / (p + r) if p and r else (0.0 if p == 0 or r == 0 else None)
        for k, v in (("precision", p), ("recall", r), ("f1", f)):
            if v is not None:
                samples[k].append(v)
    lo, hi = (1 - level) / 2, 1 - (1 - level) / 2
    out = {"point": detection_metrics(positives, negatives, predicted)}
    for k, vals in samples.items():
        vals.sort()
        out[k + "_ci"] = [vals[int(lo * (len(vals) - 1))], vals[int(hi * (len(vals) - 1))]] if vals else None
    return out
