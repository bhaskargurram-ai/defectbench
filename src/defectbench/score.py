"""Scorer for task T1 (defect detection).

Gold positives are tasks with at least one gold defect record; gold negatives
are tasks in ``clean_tasks``. A prediction file is JSONL with one object per
task: ``{"task_id": ..., "defective": true|false}``. Tasks without a prediction
count as predicted clean, so an auditor cannot gain by abstaining.

    python -m defectbench.score --defects data/v0.1/defects.jsonl \
        --clean data/v0.1/clean_tasks.jsonl --predictions preds.jsonl \
        --benchmark SWE-bench --subset verified
"""
from __future__ import annotations

import argparse
import json

from .schema import GOLD_TIERS, read_jsonl


def detection_metrics(positives: set[str], negatives: set[str], predicted_defective: set[str]) -> dict:
    overlap = positives & negatives
    if overlap:
        raise ValueError(f"{len(overlap)} task(s) are both positive and negative, e.g. {sorted(overlap)[:3]}")
    tp = len(positives & predicted_defective)
    fp = len(negatives & predicted_defective)
    fn = len(positives - predicted_defective)
    tn = len(negatives - predicted_defective)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else (0.0 if precision == 0 or recall == 0 else None)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": f1,
            "n_positive": len(positives), "n_negative": len(negatives)}


def gold_sets(defects_path: str, clean_path: str, benchmark: str, subset: str | None = None,
              restrict_to: set[str] | None = None) -> tuple[set[str], set[str]]:
    positives = {
        d["task_id"]
        for d in read_jsonl(defects_path)
        if d["benchmark"] == benchmark and d["evidence_tier"] in GOLD_TIERS and (subset is None or subset in d.get("subsets", []))
    }
    negatives = {
        c["task_id"] for c in read_jsonl(clean_path) if c["benchmark"] == benchmark and (subset is None or c.get("subset") == subset)
    }
    if restrict_to is not None:
        positives &= restrict_to
        negatives &= restrict_to
    return positives, negatives


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--defects", required=True)
    ap.add_argument("--clean", required=True)
    ap.add_argument("--predictions", required=True)
    ap.add_argument("--benchmark", required=True)
    ap.add_argument("--subset", default=None)
    ap.add_argument("--sampled-only", action="store_true",
                    help="score only tasks that appear in the predictions file (for pilot samples)")
    args = ap.parse_args()
    preds = list(read_jsonl(args.predictions))
    predicted = {p["task_id"] for p in preds if p.get("defective")}
    restrict = {p["task_id"] for p in preds} if args.sampled_only else None
    pos, neg = gold_sets(args.defects, args.clean, args.benchmark, args.subset, restrict)
    print(json.dumps(detection_metrics(pos, neg, predicted), indent=2))


if __name__ == "__main__":
    main()
