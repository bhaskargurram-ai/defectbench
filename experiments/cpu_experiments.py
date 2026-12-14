"""CPU-only experiments on DefectBench v0.1. No GPU, no API calls.

    python experiments/cpu_experiments.py --sources /path/to/sources --out results_dir

E1  corpus statistics
E2  extractor fidelity: step footprint vs the source's own flawed-step list
E3  conflict between "verified clean" and gold defects on SWE-bench Verified
E4  solve rates of flagged vs unflagged SWE-bench tasks
E5  leaderboard re-scoring by exclusion (Verified and Lite)
E6  SciCode: do defect records line up with fail-to-pass verdict flips?
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from defectbench.build import build
from defectbench.extractors import swebench_experiments as sbx
from defectbench.rescoring import kendall_tau_b, ranks, scores
from defectbench.schema import GOLD_TIERS, read_jsonl


def fmt(d) -> str:
    """Readable text for a dict of counts or a list of names."""
    if isinstance(d, dict):
        return ", ".join(f"{k} {v}" for k, v in d.items()) or "none"
    return ", ".join(str(x) for x in d) or "none"


def md_table(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(v).replace("|", "\\|") for v in row) + " |")
    return "\n".join(lines)


def main(sources: str, out: str, retrieved: str | None = None) -> dict:
    sources, out = Path(sources), Path(out)
    rel, exp = out / "defectbench_v0.1", out / "experiments"
    exp.mkdir(parents=True, exist_ok=True)
    R: dict = {}

    # ---------------------------------------------------------------- build
    summary = build(sources, rel, retrieved)
    defects = list(read_jsonl(rel / "defects.jsonl"))
    clean = list(read_jsonl(rel / "clean_tasks.jsonl"))
    df = pd.DataFrame(defects)
    df["gold"] = df["evidence_tier"].isin(GOLD_TIERS)
    R["build"] = summary

    # ------------------------------------------------------------------- E1
    e1 = (df.groupby(["benchmark", "evidence_tier", "defect_class", "direction"]).size()
            .reset_index(name="records").sort_values(["benchmark", "evidence_tier", "records"], ascending=[True, True, False]))
    e1.to_csv(exp / "e1_corpus_counts.csv", index=False)
    gold = df[df["gold"]]
    R["e1"] = {
        "records": int(len(df)), "gold": int(len(gold)), "silver": int((~df["gold"]).sum()),
        "gold_tasks": {b: int(g["task_id"].nunique()) for b, g in gold.groupby("benchmark")},
        "gold_by_class": {k: int(v) for k, v in gold["defect_class"].value_counts().items()},
        "gold_by_direction": {k: int(v) for k, v in gold["direction"].value_counts().items()},
        "scicode_subclass": {str(k): int(v) for k, v in gold[gold.benchmark == "SciCode"]["defect_subclass"].fillna("(none)").value_counts().items()},
        "clean_tasks": len(clean),
    }

    # ------------------------------------------------------------------- E2
    sv = sources / "scicode-verified" / "repo"
    fs = json.loads((sv / "analysis" / "flawed_steps.json").read_text())
    theirs = {s["step_id"] for s in fs["steps"]}
    sci = gold[gold.benchmark == "SciCode"]
    mine_all = {s for subs in sci[sci.direction == "rejects_valid"]["subtask_ids"] for s in subs}
    anomalies = {a["defect_id"] for a in fs.get("anomalies", [])}
    R["e2"] = {
        "source_flawed_steps": len(theirs), "extracted_steps": len(mine_all),
        "both": len(theirs & mine_all), "only_source": sorted(theirs - mine_all), "only_extracted": sorted(mine_all - theirs),
        "source_anomalies": sorted(anomalies),
        "source_suppressor_defects": fs["suppressor_defects"],
        "extracted_rejects_valid": int((sci.direction == "rejects_valid").sum()),
        "defects_n_field": json.loads((sv / "analysis" / "defects.json").read_text())["n"],
    }

    # ------------------------------------------------------------ SWE-bench
    ex = sources / "swebench-experiments" / "repo"
    out_rows = {}
    for split in ["verified", "lite"]:
        subs = sbx.load_submissions(ex, split)
        uni = sbx.universe(subs)
        resolved = sbx.resolved_sets(subs)
        sw = df[df.benchmark == "SWE-bench"]
        flagged = set(sw[sw.gold & sw.subsets.apply(lambda s: split in s)]["task_id"]) & uni
        silver = set(sw[(~sw.gold) & sw.subsets.apply(lambda s: split in s)]["task_id"]) & uni

        # E3 conflict
        e3 = {"universe": len(uni), "submissions": len(subs), "gold_flagged": len(flagged), "silver_flagged": len(silver),
              "gold_and_silver": len(flagged & silver), "gold_share_pct": round(100 * len(flagged) / len(uni), 2),
              "silver_share_pct": round(100 * len(silver) / len(uni), 2)}

        # E4 solve rates
        n_sub = len(resolved)
        rate = pd.Series({t: sum(t in r for r in resolved.values()) / n_sub for t in sorted(uni)}, name="solve_rate")
        tasks = rate.reset_index().rename(columns={"index": "task_id"})
        tasks["gold_flagged"] = tasks.task_id.isin(flagged)
        tasks["silver_flagged"] = tasks.task_id.isin(silver)
        tasks.to_csv(exp / f"e4_task_solve_rates_{split}.csv", index=False)

        def compare(mask: pd.Series) -> dict:
            a, b = tasks[mask].solve_rate.to_numpy(), tasks[~mask].solve_rate.to_numpy()
            u = stats.mannwhitneyu(a, b, alternative="two-sided")
            return {"n_flagged": int(len(a)), "n_other": int(len(b)),
                    "median_flagged": round(float(np.median(a)), 4), "median_other": round(float(np.median(b)), 4),
                    "mean_flagged": round(float(a.mean()), 4), "mean_other": round(float(b.mean()), 4),
                    "never_solved_flagged": int((a == 0).sum()), "never_solved_other": int((b == 0).sum()),
                    "mannwhitney_U": float(u.statistic), "p_two_sided": float(u.pvalue),
                    "auc_flagged_gt_other": round(float(u.statistic) / (len(a) * len(b)), 4)}
        e4 = {"gold": compare(tasks.gold_flagged), "silver": compare(tasks.silver_flagged)}

        # E5 re-scoring by exclusion
        s0, s1 = scores(resolved, uni), scores(resolved, uni, exclude=flagged)
        r0, r1 = ranks(s0), ranks(s1)
        lb = pd.DataFrame({"submission": list(s0)})
        lb["resolved_n"] = lb.submission.map(lambda k: len(resolved[k] & uni))
        lb["resolved_flagged_n"] = lb.submission.map(lambda k: len(resolved[k] & flagged))
        lb["score_orig"] = lb.submission.map(s0).round(3)
        lb["score_excl"] = lb.submission.map(s1).round(3)
        lb["delta_pp"] = (lb.score_excl - lb.score_orig).round(3)
        lb["rank_orig"] = lb.submission.map(r0)
        lb["rank_excl"] = lb.submission.map(r1)
        lb = lb.sort_values("rank_orig")
        lb.to_csv(exp / f"e5_rescoring_{split}.csv", index=False)
        tau_own = kendall_tau_b(lb.submission.map(s0).tolist(), lb.submission.map(s1).tolist())
        tau_scipy = float(stats.kendalltau(lb.submission.map(s0), lb.submission.map(s1)).statistic)
        top20 = lb.head(20)
        e5 = {"submissions": int(len(lb)), "excluded_tasks": len(flagged), "kept_tasks": len(uni) - len(flagged),
              "kendall_tau_b": round(tau_own, 5), "kendall_tau_b_scipy": round(tau_scipy, 5),
              "rank_changed": int((lb.rank_orig != lb.rank_excl).sum()),
              "rank_changed_pct": round(100 * float((lb.rank_orig != lb.rank_excl).mean()), 1),
              "top20_rank_changed": int((top20.rank_orig != top20.rank_excl).sum()),
              "delta_pp_min": float(lb.delta_pp.min()), "delta_pp_max": float(lb.delta_pp.max()), "delta_pp_mean": round(float(lb.delta_pp.mean()), 3),
              "max_abs_rank_shift": float((lb.rank_orig - lb.rank_excl).abs().max())}
        out_rows[split] = {"e3": e3, "e4": e4, "e5": e5}
    R["swebench"] = out_rows

    # ------------------------------------------------------------------- E6
    fl = json.loads((sv / "analysis" / "flips.json").read_text())
    rows = []
    for model, m in fl["per_model"].items():
        fixed = set(m["fixed"])
        rows.append({"model": model, "orig_score": m["orig_score"], "corrected_score": m["run4_score"],
                     "steps_fail_to_pass": len(fixed), "of_which_have_record": len(fixed & mine_all),
                     "share_with_record_pct": round(100 * len(fixed & mine_all) / len(fixed), 1),
                     "steps_with_record": len(mine_all), "of_which_flipped": len(fixed & mine_all),
                     "share_flipped_pct": round(100 * len(fixed & mine_all) / len(mine_all), 1)})
    union = set(fl["union_fixed"])
    rows.append({"model": "union of 4 models", "orig_score": "", "corrected_score": "",
                 "steps_fail_to_pass": len(union), "of_which_have_record": len(union & mine_all),
                 "share_with_record_pct": round(100 * len(union & mine_all) / len(union), 1),
                 "steps_with_record": len(mine_all), "of_which_flipped": len(union & mine_all),
                 "share_flipped_pct": round(100 * len(union & mine_all) / len(mine_all), 1)})
    e6 = pd.DataFrame(rows)
    e6.to_csv(exp / "e6_scicode_flip_alignment.csv", index=False)
    R["e6"] = rows

    (exp / "results.json").write_text(json.dumps(R, indent=2) + "\n")

    # --------------------------------------------------------------- report
    v, l = out_rows["verified"], out_rows["lite"]
    e5tab = pd.DataFrame([{"split": s, **out_rows[s]["e5"]} for s in ["verified", "lite"]])[
        ["split", "submissions", "excluded_tasks", "kept_tasks", "kendall_tau_b", "rank_changed", "rank_changed_pct",
         "top20_rank_changed", "delta_pp_min", "delta_pp_max", "delta_pp_mean", "max_abs_rank_shift"]]
    e4tab = pd.DataFrame([{"split": s, "flag": f, **out_rows[s]["e4"][f]} for s in ["verified", "lite"] for f in ["gold", "silver"]])[
        ["split", "flag", "n_flagged", "n_other", "median_flagged", "median_other", "never_solved_flagged", "never_solved_other",
         "auc_flagged_gt_other", "p_two_sided"]]
    e4tab["p_two_sided"] = e4tab.p_two_sided.map(lambda p: f"{p:.2e}")
    e1tab = e1.copy()
    rep = f"""# DefectBench v0.1: build and CPU experiments

Sources frozen {retrieved or 'today'}. No GPU and no API calls were used.

## E1. Corpus

v0.1 holds {R['e1']['records']} records: {R['e1']['gold']} gold and {R['e1']['silver']} silver, plus {R['e1']['clean_tasks']} clean tasks.
Gold records cover {R['e1']['gold_tasks'].get('SciCode', 0)} SciCode problems and {R['e1']['gold_tasks'].get('SWE-bench', 0)} SWE-bench tasks.
Gold records by unified class: {fmt(R['e1']['gold_by_class'])}. By direction: {fmt(R['e1']['gold_by_direction'])}.
The unified class of SciCode records comes from a rule on the touched fields (rule-v0), not from review.

{md_table(e1tab)}

Rows are in `experiments/e1_corpus_counts.csv`.

## E2. Extractor fidelity (SciCode-Verified)

The source's own list names {R['e2']['source_flawed_steps']} subproblems hit by a score-suppressing defect. The extractor's step
footprint for records with direction rejects_valid has {R['e2']['extracted_steps']} steps; {R['e2']['both']} are in both.
Only in the source list: {fmt(R['e2']['only_source'])}. Only in the extraction: {fmt(R['e2']['only_extracted'])}.
The source itself flags defect {fmt(R['e2']['source_anomalies'])} as naming a step outside its scored universe.
The source file holds {R['e2']['defects_n_field']} defect entries, of which {R['e2']['extracted_rejects_valid']} are score-suppressing
(the source counts {R['e2']['source_suppressor_defects']}).

## E3. "Verified" is not the same as clean

Of the {v['e3']['universe']} SWE-bench Verified tasks, {v['e3']['gold_flagged']} ({v['e3']['gold_share_pct']}%) carry a gold insufficient-test record
and {v['e3']['silver_flagged']} ({v['e3']['silver_share_pct']}%) a silver parser-annotation record; {v['e3']['gold_and_silver']} carry both.
For Lite ({l['e3']['universe']} tasks) the counts are {l['e3']['gold_flagged']} gold and {l['e3']['silver_flagged']} silver.

## E4. Solve rates of flagged tasks

Solve rate of a task is the share of leaderboard submissions that resolve it ({v['e3']['submissions']} Verified, {l['e3']['submissions']} Lite submissions).
AUC is the probability that a flagged task has a higher solve rate than an unflagged one (Mann-Whitney U, two-sided p).

{md_table(e4tab)}

Rows per task are in `experiments/e4_task_solve_rates_verified.csv`.

Selection caveat: UTBoost can only flag a task when some submitted patch passes the original tests, so tasks that
nobody solves cannot be flagged. A higher solve rate among gold-flagged tasks is partly built in.

## E5. Leaderboard re-scoring by exclusion

Each submission is re-scored after removing the gold-flagged tasks from numerator and denominator.

{md_table(e5tab)}

Rows per submission are in `experiments/e5_rescoring_verified.csv`.

Exclusion is the weakest correction: it drops a task instead of re-running the stronger tests on each patch.
Re-running needs the SWE-bench containers and the submitted patches, which is not part of this run.

## E6. SciCode: defect records and verdict flips

For four models the source reports which subproblems went from fail to pass on the corrected benchmark.
The table asks how many of those subproblems carry a DefectBench rejects_valid record.

{md_table(e6)}

Rows are in `experiments/e6_scicode_flip_alignment.csv`.

Flips without a record sit on subproblems that no defect names directly: the footprint follows the source's
conservative rule and does not spread problem-level defects over every subproblem.
This uses the source's own re-grading output, so it checks that the records line up with the score changes;
it is not an independent replication.

## Not done here

- OpenAI's SWE-bench annotation file could not be downloaded from this machine, so its records are not in v0.1.
- Auditor baselines (task T1) need API calls or a GPU; they are in the Colab notebook.
- No second annotator has reviewed any record yet.
"""
    (out / "REPORT.md").write_text(rep)
    return R


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", required=True)
    ap.add_argument("--out", default=".")
    ap.add_argument("--retrieved", default=None)
    a = ap.parse_args()
    print(json.dumps(main(a.sources, a.out, a.retrieved), indent=2)[:4000])
