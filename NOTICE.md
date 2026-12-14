# Notices

DefectBench records are derived from the following sources. Each record names its source and the pinned
commit in `provenance` and `evidence_refs`.

## SciCode-Verified

- https://github.com/flyingwagner/scicode-verified (Apache License 2.0)
- Used: `analysis/defects.json`. The fields `subcategory` and `action` are reproduced in
  `provenance.source_labels.subcategory` and `provenance.source_action`. Before/after excerpts and
  rationales, which quote benchmark text, are not reproduced.
- Please cite both SciCode and SciCode-Verified when using these records.

## UTBoost

- https://github.com/CUHK-Shenzhen-SE/UTBoost (MIT License, Copyright (c) 2025 CUHK-Shenzhen-SE)
- Used: the keys of `assets/useful_scripts/augTest.json` and of the two
  `update_SWE_Bench/updated_parser_test_instance_dict*.json` files (task identifiers only). Test code is
  not reproduced.
- Yu, Zhu, He and Kang. UTBoost: Rigorous Evaluation of Coding Agents on SWE-Bench. ACL 2025.
  doi:10.18653/v1/2025.acl-long.189

## SWE-bench experiments

- https://github.com/SWE-bench/experiments
- Used: per-submission lists of resolved task identifiers, to derive the Verified and Lite task universes
  and the re-scoring tables. No defect records come from this source.
