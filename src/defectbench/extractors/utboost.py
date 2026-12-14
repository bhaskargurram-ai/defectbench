"""Extractor for UTBoost (github.com/CUHK-Shenzhen-SE/UTBoost, MIT).

Two kinds of record come out of this source:

* ``augTest.json``: SWE-bench tasks whose tests were too weak to reject wrong
  patches. The UTBoost authors confirmed each one by manual review, so these
  are gold (tier E3).
* ``updated_parser_test_instance_dict*.json``: tasks whose FAIL_TO_PASS or
  PASS_TO_PASS annotation changes under UTBoost's refined log parser. These are
  tool output and are kept as silver (tier S).

Test code is not copied; records point to the file and key upstream.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from ..schema import DefectRecord

SOURCE = "utboost"
REPO_URL = "https://github.com/CUHK-Shenzhen-SE/UTBoost"
AUG_FILE = "assets/useful_scripts/augTest.json"
PARSER_FILES = {
    "lite": "update_SWE_Bench/updated_parser_test_instance_dict.json",
    "verified": "update_SWE_Bench/updated_parser_test_instance_dict_verified.json",
}


def _subsets(task_id: str, verified_ids: Iterable[str], lite_ids: Iterable[str]) -> list[str]:
    out = []
    if task_id in verified_ids:
        out.append("verified")
    if task_id in lite_ids:
        out.append("lite")
    return out


def extract(
    repo_dir: str | Path,
    commit: str = "unknown",
    verified_ids: Iterable[str] = (),
    lite_ids: Iterable[str] = (),
) -> list[DefectRecord]:
    repo_dir = Path(repo_dir)
    verified_ids, lite_ids = set(verified_ids), set(lite_ids)
    records: list[DefectRecord] = []

    aug = json.loads((repo_dir / AUG_FILE).read_text(encoding="utf-8"))
    for task_id in sorted(aug):
        records.append(
            DefectRecord(
                defect_id=f"swebench:{task_id}:utboost-aug",
                benchmark="SWE-bench",
                benchmark_version="princeton-nlp/SWE-bench @ 4c21a4831d80b66e976f2a5ce946a0abded7a2aa",
                task_id=task_id,
                subsets=_subsets(task_id, verified_ids, lite_ids),
                artifacts=["evaluator"],
                location=["FAIL_TO_PASS / PASS_TO_PASS test suite"],
                defect_class="evaluation",
                defect_subclass="EVAL-COVERAGE",
                direction="accepts_invalid",
                evidence_tier="E3",
                evidence_refs=[f"{REPO_URL}/blob/{commit}/{AUG_FILE}#{task_id}"],
                fix=f"augmented tests under key {task_id!r} in {AUG_FILE} ({REPO_URL} @ {commit})",
                description=(
                    f"SWE-bench task {task_id}: the tests accept patches that do not resolve the issue; "
                    "UTBoost adds confirmed tests that reject them."
                ),
                provenance={
                    "source": SOURCE,
                    "source_id": task_id,
                    "source_license": "MIT",
                    "source_labels": {"kind": "insufficient test cases"},
                },
            ).validate()
        )

    for subset, rel in PARSER_FILES.items():
        path = repo_dir / rel
        if not path.exists():
            continue
        changed = json.loads(path.read_text(encoding="utf-8"))
        for task_id in sorted(changed):
            records.append(
                DefectRecord(
                    defect_id=f"swebench:{task_id}:utboost-parser-{subset}",
                    benchmark="SWE-bench",
                    benchmark_version="princeton-nlp/SWE-bench @ 4c21a4831d80b66e976f2a5ce946a0abded7a2aa",
                    task_id=task_id,
                    subsets=[subset],
                    artifacts=["evaluator"],
                    location=["FAIL_TO_PASS / PASS_TO_PASS annotation"],
                    defect_class="evaluation",
                    defect_subclass="EVAL-MISMATCH",
                    direction="unknown",
                    evidence_tier="S",
                    evidence_refs=[f"{REPO_URL}/blob/{commit}/{rel}#{task_id}"],
                    fix=f"re-collected annotation under key {task_id!r} in {rel} ({REPO_URL} @ {commit})",
                    description=(
                        f"SWE-bench task {task_id} ({subset}): the test-status annotation changes when logs are "
                        "re-parsed with UTBoost's refined parser."
                    ),
                    provenance={
                        "source": SOURCE,
                        "source_id": task_id,
                        "source_license": "MIT",
                        "source_labels": {"kind": "parser annotation change", "subset": subset},
                    },
                ).validate()
            )
    return records
