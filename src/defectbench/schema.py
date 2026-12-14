"""Record schema for DefectBench.

One record describes one confirmed or suspected defect in one task of a public
AI benchmark. Records carry pointers and labels, never benchmark task text.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

SCHEMA_VERSION = "0.1.0"

ARTIFACTS = ("instruction", "ground_truth", "evaluator", "environment")
CLASSES = ("instruction", "ground_truth", "evaluation", "environment", "integrity")
DIRECTIONS = ("rejects_valid", "accepts_invalid", "neutral", "unknown")
SEVERITIES = ("minor", "major", None)

# Evidence tiers, strongest first. "S" (silver) is tool output only.
TIERS = ("E1", "E2", "E3", "E4", "S")
GOLD_TIERS = ("E1", "E2", "E3", "E4")
TIER_MEANING = {
    "E1": "fixed by the benchmark's maintainers",
    "E2": "confirmed by the benchmark's authors",
    "E3": "confirmed by independent experts or several annotators",
    "E4": "machine-checkable certificate",
    "S": "tool output only, not individually confirmed",
}


class SchemaError(ValueError):
    pass


@dataclass
class DefectRecord:
    defect_id: str
    benchmark: str
    benchmark_version: str
    task_id: str
    defect_class: str
    direction: str
    evidence_tier: str
    description: str
    subtask_ids: list[str] = field(default_factory=list)
    subsets: list[str] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)
    location: list[str] = field(default_factory=list)
    defect_subclass: str | None = None
    class_method: str = "rule-v0"
    severity: str | None = None
    evidence_refs: list[str] = field(default_factory=list)
    fix: str | None = None
    provenance: dict = field(default_factory=dict)
    score_links: list[str] = field(default_factory=list)

    @property
    def is_gold(self) -> bool:
        return self.evidence_tier in GOLD_TIERS

    def validate(self) -> "DefectRecord":
        def need(cond: bool, msg: str) -> None:
            if not cond:
                raise SchemaError(f"{self.defect_id or '<no id>'}: {msg}")

        need(bool(self.defect_id) and " " not in self.defect_id, "defect_id must be non-empty without spaces")
        need(bool(self.benchmark), "benchmark is required")
        need(bool(self.benchmark_version), "benchmark_version is required")
        need(bool(self.task_id), "task_id is required")
        need(self.defect_class in CLASSES, f"unknown defect_class {self.defect_class!r}")
        need(self.direction in DIRECTIONS, f"unknown direction {self.direction!r}")
        need(self.evidence_tier in TIERS, f"unknown evidence_tier {self.evidence_tier!r}")
        need(self.severity in SEVERITIES, f"unknown severity {self.severity!r}")
        need(all(a in ARTIFACTS for a in self.artifacts), f"unknown artifact in {self.artifacts!r}")
        need(bool(self.description), "description is required")
        need(bool(self.evidence_refs), "at least one evidence reference is required")
        need("source" in self.provenance, "provenance.source is required")
        return self

    def to_dict(self) -> dict:
        d = asdict(self)
        d["schema_version"] = SCHEMA_VERSION
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "DefectRecord":
        d = {k: v for k, v in d.items() if k != "schema_version"}
        return cls(**d)


def write_jsonl(records: Iterable[DefectRecord | dict], path: str | Path) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8") as fh:
        for r in records:
            row = r.to_dict() if isinstance(r, DefectRecord) else r
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            n += 1
    return n


def read_jsonl(path: str | Path) -> Iterator[dict]:
    with Path(path).open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def read_defects(path: str | Path) -> list[DefectRecord]:
    return [DefectRecord.from_dict(d).validate() for d in read_jsonl(path)]


def check_unique_ids(records: Iterable[DefectRecord]) -> None:
    seen: set[str] = set()
    for r in records:
        if r.defect_id in seen:
            raise SchemaError(f"duplicate defect_id {r.defect_id}")
        seen.add(r.defect_id)
