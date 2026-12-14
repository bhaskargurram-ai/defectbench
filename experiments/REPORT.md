# DefectBench v0.1: build and CPU experiments

Sources frozen 2026-12-14. No GPU and no API calls were used.

## E1. Corpus

v0.1 holds 735 records: 300 gold and 435 silver, plus 474 clean tasks.
Gold records cover 63 SciCode problems and 36 SWE-bench tasks.
Gold records by unified class: instruction 192, evaluation 101, ground_truth 7. By direction: rejects_valid 192, neutral 64, accepts_invalid 44.
The unified class of SciCode records comes from a rule on the touched fields (rule-v0), not from review.

| benchmark | evidence_tier | defect_class | direction | records |
| --- | --- | --- | --- | --- |
| SWE-bench | E3 | evaluation | accepts_invalid | 36 |
| SWE-bench | S | evaluation | unknown | 435 |
| SciCode | E3 | instruction | rejects_valid | 133 |
| SciCode | E3 | instruction | neutral | 59 |
| SciCode | E3 | evaluation | rejects_valid | 52 |
| SciCode | E3 | evaluation | accepts_invalid | 8 |
| SciCode | E3 | ground_truth | rejects_valid | 7 |
| SciCode | E3 | evaluation | neutral | 5 |

Rows are in `experiments/e1_corpus_counts.csv`.

## E2. Extractor fidelity (SciCode-Verified)

The source's own list names 155 subproblems hit by a score-suppressing defect. The extractor's step
footprint for records with direction rejects_valid has 156 steps; 155 are in both.
Only in the source list: none. Only in the extraction: 62.1.
The source itself flags defect 62-d1 as naming a step outside its scored universe.
The source file holds 264 defect entries, of which 192 are score-suppressing
(the source counts 192).

## E3. "Verified" is not the same as clean

Of the 500 SWE-bench Verified tasks, 26 (5.2%) carry a gold insufficient-test record
and 271 (54.2%) a silver parser-annotation record; 20 carry both.
For Lite (300 tasks) the counts are 24 gold and 164 silver.

## E4. Solve rates of flagged tasks

Solve rate of a task is the share of leaderboard submissions that resolve it (135 Verified, 84 Lite submissions).
AUC is the probability that a flagged task has a higher solve rate than an unflagged one (Mann-Whitney U, two-sided p).

| split | flag | n_flagged | n_other | median_flagged | median_other | never_solved_flagged | never_solved_other | auc_flagged_gt_other | p_two_sided |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| verified | gold | 26 | 474 | 0.7741 | 0.5407 | 0 | 29 | 0.6612 | 5.61e-03 |
| verified | silver | 271 | 229 | 0.5556 | 0.5556 | 17 | 12 | 0.4953 | 8.57e-01 |
| lite | gold | 24 | 276 | 0.6488 | 0.1845 | 0 | 35 | 0.7997 | 1.09e-06 |
| lite | silver | 164 | 136 | 0.2917 | 0.2024 | 24 | 11 | 0.5093 | 7.83e-01 |

Rows per task are in `experiments/e4_task_solve_rates_verified.csv`.

Selection caveat: UTBoost can only flag a task when some submitted patch passes the original tests, so tasks that
nobody solves cannot be flagged. A higher solve rate among gold-flagged tasks is partly built in.

## E5. Leaderboard re-scoring by exclusion

Each submission is re-scored after removing the gold-flagged tasks from numerator and denominator.

| split | submissions | excluded_tasks | kept_tasks | kendall_tau_b | rank_changed | rank_changed_pct | top20_rank_changed | delta_pp_min | delta_pp_max | delta_pp_mean | max_abs_rank_shift |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| verified | 135 | 26 | 474 | 0.99168 | 83 | 61.5 | 7 | -1.874 | 0.241 | -0.93 | 3.5 |
| lite | 84 | 24 | 276 | 0.97587 | 63 | 75.0 | 10 | -4.406 | 0.261 | -2.655 | 3.5 |

Rows per submission are in `experiments/e5_rescoring_verified.csv`.

Exclusion is the weakest correction: it drops a task instead of re-running the stronger tests on each patch.
Re-running needs the SWE-bench containers and the submitted patches, which is not part of this run.

## E6. SciCode: defect records and verdict flips

For four models the source reports which subproblems went from fail to pass on the corrected benchmark.
The table asks how many of those subproblems carry a DefectBench rejects_valid record.

| model | orig_score | corrected_score | steps_fail_to_pass | of_which_have_record | share_with_record_pct | steps_with_record | of_which_flipped | share_flipped_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-5.5 | 160/287 | 273/287 | 115 | 98 | 85.2 | 156 | 98 | 62.8 |
| gemini-flash | 165/287 | 279/287 | 115 | 94 | 81.7 | 156 | 94 | 60.3 |
| opus-4.8 | 152/287 | 265/287 | 118 | 89 | 75.4 | 156 | 89 | 57.1 |
| glm-5.2 | 144/287 | 242/287 | 113 | 89 | 78.8 | 156 | 89 | 57.1 |
| union of 4 models |  |  | 164 | 123 | 75.0 | 156 | 123 | 78.8 |

Rows are in `experiments/e6_scicode_flip_alignment.csv`.

Flips without a record sit on subproblems that no defect names directly: the footprint follows the source's
conservative rule and does not spread problem-level defects over every subproblem.
This uses the source's own re-grading output, so it checks that the records line up with the score changes;
it is not an independent replication.

## Not done here

- OpenAI's SWE-bench annotation file could not be downloaded from this machine, so its records are not in v0.1.
- Auditor baselines (task T1) need API calls or a GPU; they are in the Colab notebook.
- No second annotator has reviewed any record yet.
