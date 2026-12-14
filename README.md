# DefectBench

A cross-benchmark corpus of confirmed defects in AI benchmarks, built so that automated benchmark
auditors can be scored against shared ground truth.

**Status: v0.1, early draft.** Two defect sources are merged. No record has been reviewed by a second
annotator yet, and the unified class of SciCode records comes from a rule, not from review.

## What v0.1 holds

| | Records | Evidence |
| --- | --- | --- |
| SciCode (63 problems) | 264 gold | Corrections logged by SciCode-Verified |
| SWE-bench, insufficient tests | 36 gold (26 in Verified, 24 in Lite) | Manually confirmed by the UTBoost authors |
| SWE-bench, parser annotation changes | 435 silver | UTBoost's refined log parser, not individually confirmed |
| SWE-bench Verified clean tasks | 474 | Verified members with no gold defect in this release |

Records carry labels and pointers to the pinned upstream commit. Benchmark task text and tests are not
copied.

## Layout

```
src/defectbench/        schema, extractors, build, scorer (T1), re-scoring helpers (T4), auditor prompt helpers
data/v0.1/              defects.jsonl, clean_tasks.jsonl, sources.json, summary.json
experiments/            cpu_experiments.py, REPORT.md, results/
notebooks/              Colab notebook for the baselines that need an API key or a GPU
tests/                  unit tests
```

## Quick start

```bash
pip install -e ".[dev,experiments]"
pytest

# rebuild the release from frozen source checkouts
python -m defectbench.build --sources /path/to/sources --out data/v0.1

# score an auditor's predictions on SWE-bench Verified (task T1)
python -m defectbench.score --defects data/v0.1/defects.jsonl --clean data/v0.1/clean_tasks.jsonl \
    --predictions preds.jsonl --benchmark SWE-bench --subset verified
```

`--sources` holds one folder per source, each with a `repo` checkout: `scicode-verified/repo`,
`utboost/repo`, `swebench-experiments/repo`. The commits used for v0.1 are in `data/v0.1/sources.json`.

## Record schema

Each line of `defects.jsonl` has: `defect_id`, `benchmark`, `benchmark_version`, `task_id`, `subtask_ids`,
`subsets`, `artifacts`, `location`, `defect_class`, `defect_subclass`, `class_method`, `direction`,
`severity`, `evidence_tier`, `evidence_refs`, `fix`, `description`, `provenance`, `score_links`.

Evidence tiers: `E1` fixed by maintainers, `E2` confirmed by the benchmark's authors, `E3` confirmed by
independent experts or several annotators, `E4` machine-checkable certificate, `S` tool output only.
Gold means `E1` to `E4`.

## First results

`experiments/REPORT.md` has the CPU-only experiments on v0.1: corpus counts, an extractor fidelity check,
the overlap between SWE-bench Verified and gold defects, solve rates of flagged tasks, leaderboard
re-scoring by exclusion, and the alignment of SciCode records with verdict flips.

## Not in v0.1

- OpenAI's SWE-bench annotation file (not reachable from the build machine; the notebook fetches it).
- BenchGuard, Terminal-Bench 2, Lean and multiple-choice sources.
- Auditor baselines, second-annotator review, maintainer confirmations.

## Licenses

Code: Apache 2.0 (`LICENSE`). Records derived from third-party sources keep those sources' terms; see
`NOTICE.md`.
