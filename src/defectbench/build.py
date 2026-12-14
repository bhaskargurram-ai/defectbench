"""Build a DefectBench release from frozen source checkouts.

    python -m defectbench.build --sources /path/to/sources --out data/v0.1

``--sources`` holds one folder per source, each with a ``repo`` checkout:
``scicode-verified/repo``, ``utboost/repo``, ``swebench-experiments/repo``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from datetime import date
from pathlib import Path

from .extractors import scicode_verified, swebench_experiments, utboost
from .schema import SCHEMA_VERSION, DefectRecord, check_unique_ids, write_jsonl


def git_commit(repo: Path) -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception:
        return "unknown"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build(sources: str | Path, out: str | Path, retrieved: str | None = None) -> dict:
    sources, out = Path(sources), Path(out)
    retrieved = retrieved or date.today().isoformat()

    sv = sources / "scicode-verified" / "repo"
    ut = sources / "utboost" / "repo"
    ex = sources / "swebench-experiments" / "repo"
    commits = {name: git_commit(p) for name, p in [("scicode-verified", sv), ("utboost", ut), ("swebench-experiments", ex)]}

    verified_subs = swebench_experiments.load_submissions(ex, "verified")
    lite_subs = swebench_experiments.load_submissions(ex, "lite")
    verified_ids = swebench_experiments.universe(verified_subs)
    lite_ids = swebench_experiments.universe(lite_subs)

    records: list[DefectRecord] = []
    records += scicode_verified.extract(sv, commits["scicode-verified"])
    records += utboost.extract(ut, commits["utboost"], verified_ids, lite_ids)
    check_unique_ids(records)
    records.sort(key=lambda r: r.defect_id)

    # Clean tasks: SWE-bench Verified members with no gold defect from any source.
    gold_swebench = {r.task_id for r in records if r.benchmark == "SWE-bench" and r.is_gold}
    clean = [
        {
            "benchmark": "SWE-bench",
            "subset": "verified",
            "task_id": t,
            "basis": "member of SWE-bench Verified (human-annotated subset); no gold defect in this release",
            "schema_version": SCHEMA_VERSION,
        }
        for t in sorted(verified_ids - gold_swebench)
    ]

    source_rows = [
        {
            "name": "scicode-verified",
            "url": scicode_verified.REPO_URL,
            "commit": commits["scicode-verified"],
            "license": "Apache-2.0",
            "files": {scicode_verified.DEFECTS_FILE: sha256(sv / scicode_verified.DEFECTS_FILE)},
            "role": "defects (gold)",
        },
        {
            "name": "utboost",
            "url": utboost.REPO_URL,
            "commit": commits["utboost"],
            "license": "MIT",
            "files": {
                rel: sha256(ut / rel)
                for rel in [utboost.AUG_FILE, *utboost.PARSER_FILES.values()]
                if (ut / rel).exists()
            },
            "role": "defects (gold: augmented tests; silver: parser annotation changes)",
        },
        {
            "name": "swebench-experiments",
            "url": swebench_experiments.REPO_URL,
            "commit": commits["swebench-experiments"],
            "license": "see repository",
            "files": {},
            "role": "task universes and per-submission resolved sets (no defects)",
        },
    ]
    for row in source_rows:
        row["retrieved"] = retrieved

    out.mkdir(parents=True, exist_ok=True)
    n_def = write_jsonl(records, out / "defects.jsonl")
    n_clean = write_jsonl(clean, out / "clean_tasks.jsonl")
    (out / "sources.json").write_text(json.dumps(source_rows, indent=2) + "\n", encoding="utf-8")

    summary = {
        "schema_version": SCHEMA_VERSION,
        "defects": n_def,
        "gold": sum(r.is_gold for r in records),
        "silver": sum(not r.is_gold for r in records),
        "clean_tasks": n_clean,
        "by_benchmark_tier": {f"{b}|{t}": n for (b, t), n in sorted(Counter((r.benchmark, r.evidence_tier) for r in records).items())},
        "verified_universe": len(verified_ids),
        "lite_universe": len(lite_ids),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sources", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--retrieved", default=None, help="ISO date the sources were frozen (default: today)")
    args = ap.parse_args()
    print(json.dumps(build(args.sources, args.out, args.retrieved), indent=2))


if __name__ == "__main__":
    main()
