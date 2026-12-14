import json

import pytest

from defectbench.extractors import scicode_verified, swebench_experiments, utboost
from defectbench.rescoring import kendall_tau_b, ranks, scores
from defectbench.schema import DefectRecord, SchemaError, check_unique_ids, read_defects, write_jsonl
from defectbench.score import detection_metrics, gold_sets


def make_record(**kw):
    base = dict(
        defect_id="b:t:1", benchmark="B", benchmark_version="v1", task_id="t", defect_class="evaluation",
        direction="accepts_invalid", evidence_tier="E3", description="d", evidence_refs=["http://x"],
        provenance={"source": "s"},
    )
    base.update(kw)
    return DefectRecord(**base)


def test_schema_roundtrip(tmp_path):
    rec = make_record().validate()
    path = tmp_path / "d.jsonl"
    assert write_jsonl([rec], path) == 1
    assert read_defects(path)[0] == rec


@pytest.mark.parametrize("bad", [
    dict(defect_class="nope"), dict(direction="up"), dict(evidence_tier="E9"), dict(artifacts=["x"]),
    dict(evidence_refs=[]), dict(provenance={}), dict(defect_id="has space"), dict(severity="huge"),
])
def test_schema_rejects(bad):
    with pytest.raises(SchemaError):
        make_record(**bad).validate()


def test_unique_ids():
    with pytest.raises(SchemaError):
        check_unique_ids([make_record(), make_record()])


def test_scicode_helpers():
    assert scicode_verified.artifacts_of(["sub_steps[0](step 5.1).test_cases", "general_tests"]) == ["evaluator"]
    assert scicode_verified.artifacts_of(["targets/40.json (gold)", "problem_io"]) == ["ground_truth", "instruction"]
    assert scicode_verified.classify(4, ["instruction"]) == ("evaluation", "EVAL-STOCHASTIC")
    assert scicode_verified.classify(6, ["evaluator"]) == ("evaluation", "EVAL-TOLERANCE")
    assert scicode_verified.classify(5, ["instruction", "ground_truth"]) == ("ground_truth", None)
    assert scicode_verified.classify(5, ["evaluator"]) == ("evaluation", None)
    # only step ids of this problem are kept; "0.5" and "v2.2" are not steps
    assert scicode_verified.step_ids("11", "step 11.6; step 11.7", ["targets.11.12 (x)", "omega=0.5 v2.2"]) == ["11.6", "11.7", "11.12"]
    assert scicode_verified.step_ids("13", "13.9", ["sub_steps[8](13.10).test_cases", "targets/40.json"]) == ["13.9", "13.10"]


def test_scicode_extract(tmp_path):
    repo = tmp_path / "repo"
    (repo / "analysis").mkdir(parents=True)
    (repo / "scicode_verified").mkdir()
    (repo / "scicode_verified" / "manifest.json").write_text(json.dumps({"version": "v9"}))
    defects = [
        {"defect_id": "5-d1", "problem_id": "5", "step": "5.1", "fields_involved": ["sub_steps[0](step 5.1).test_cases"],
         "seed_category": 5, "seed_category_name": "Genuine defect", "subcategory": "s", "direction": "leaky/too-easy",
         "action": "a", "before_excerpt": "SECRET-BEFORE", "after_excerpt": "SECRET-AFTER", "rationale": "SECRET-R",
         "source": "ledger", "ledger_round": "R3", "confidence": "high"},
        {"defect_id": "7-d2", "problem_id": "7", "step": "7.2", "fields_involved": ["sub_steps[1].step_description_prompt"],
         "seed_category": 6, "seed_category_name": "Over-tight tolerance", "subcategory": "s", "direction": "too-strict/wrong",
         "action": "a", "before_excerpt": "", "after_excerpt": "", "rationale": "", "source": "inferred", "ledger_round": "",
         "confidence": "medium"},
    ]
    (repo / "analysis" / "defects.json").write_text(json.dumps({"n": 2, "defects": defects}))
    recs = scicode_verified.extract(repo, "abc")
    assert [r.defect_id for r in recs] == ["scicode:5:5-d1", "scicode:7:7-d2"]
    assert recs[0].direction == "accepts_invalid" and recs[0].defect_class == "evaluation"
    assert recs[1].defect_subclass == "EVAL-TOLERANCE" and recs[1].direction == "rejects_valid"
    assert all(r.evidence_tier == "E3" and "v9" in r.fix for r in recs)
    # benchmark text must never be copied into a record
    dumped = json.dumps([r.to_dict() for r in recs])
    assert "SECRET" not in dumped


def test_utboost_extract(tmp_path):
    repo = tmp_path / "repo"
    (repo / "assets" / "useful_scripts").mkdir(parents=True)
    (repo / "update_SWE_Bench").mkdir()
    (repo / "assets" / "useful_scripts" / "augTest.json").write_text(json.dumps({"a__a-1": {"aug_test": "DIFF"}, "b__b-2": {"aug_test": "DIFF"}}))
    (repo / "update_SWE_Bench" / "updated_parser_test_instance_dict_verified.json").write_text(json.dumps({"a__a-1": {}, "c__c-3": {}}))
    recs = utboost.extract(repo, "abc", verified_ids={"a__a-1", "c__c-3"}, lite_ids={"b__b-2"})
    gold = [r for r in recs if r.is_gold]
    silver = [r for r in recs if not r.is_gold]
    assert {r.task_id for r in gold} == {"a__a-1", "b__b-2"} and len(silver) == 2
    assert {tuple(r.subsets) for r in gold} == {("verified",), ("lite",)}
    assert all(r.defect_subclass == "EVAL-COVERAGE" for r in gold)
    assert "DIFF" not in json.dumps([r.to_dict() for r in recs])


def test_experiments_reader(tmp_path):
    d = tmp_path / "evaluation" / "verified" / "sub1" / "results"
    d.mkdir(parents=True)
    (d / "results.json").write_text(json.dumps({"resolved": ["t1"], "no_generation": ["t2"]}))
    subs = swebench_experiments.load_submissions(tmp_path, "verified")
    assert swebench_experiments.universe(subs) == {"t1", "t2"}
    assert swebench_experiments.resolved_sets(subs) == {"sub1": {"t1"}}


def test_detection_metrics():
    m = detection_metrics({"p1", "p2"}, {"n1", "n2", "n3"}, {"p1", "n1"})
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (1, 1, 1, 2)
    assert m["precision"] == 0.5 and m["recall"] == 0.5 and m["f1"] == 0.5
    assert detection_metrics({"p"}, {"n"}, set())["precision"] is None
    with pytest.raises(ValueError):
        detection_metrics({"x"}, {"x"}, set())


def test_gold_sets(tmp_path):
    write_jsonl([make_record(task_id="p", subsets=["verified"]),
                 make_record(defect_id="b:q:1", task_id="q", evidence_tier="S", subsets=["verified"])], tmp_path / "d.jsonl")
    write_jsonl([{"benchmark": "B", "subset": "verified", "task_id": "n"}], tmp_path / "c.jsonl")
    pos, neg = gold_sets(str(tmp_path / "d.jsonl"), str(tmp_path / "c.jsonl"), "B", "verified")
    assert pos == {"p"} and neg == {"n"}  # silver records are not positives


def test_rescoring():
    resolved = {"a": {"t1", "t2", "t3"}, "b": {"t1", "t4"}, "c": {"t4"}}
    uni = {"t1", "t2", "t3", "t4"}
    s0 = scores(resolved, uni)
    assert s0 == {"a": 75.0, "b": 50.0, "c": 25.0}
    s1 = scores(resolved, uni, exclude={"t2", "t3"})
    assert s1 == {"a": 50.0, "b": 100.0, "c": 50.0}
    assert ranks(s1) == {"b": 1.0, "a": 2.5, "c": 2.5}
    assert kendall_tau_b([1, 2, 3], [1, 2, 3]) == 1.0
    assert kendall_tau_b([1, 2, 3], [3, 2, 1]) == -1.0
