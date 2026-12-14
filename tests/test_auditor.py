from defectbench.auditor import bootstrap_ci, build_prompt, parse_verdict, sample_tasks


def test_build_prompt_clips_and_fills():
    task = {"repo": "a/b", "problem_statement": "X" * 50000, "patch": "P", "test_patch": "T", "FAIL_TO_PASS": ["t1", "t2"]}
    p = build_prompt(task, max_chars=4000)
    assert "a/b" in p and "[... truncated ...]" in p and '["t1", "t2"]' in p
    assert len(p) < 4000 + 2500  # template overhead only
    assert "{" + "repo" + "}" not in p


def test_parse_verdict():
    assert parse_verdict('{"defective": true, "defect_class": "evaluation", "reason": "weak"}')["defective"] is True
    assert parse_verdict('Sure.\n```json\n{"defective": false, "defect_class": "none", "reason": "ok"}\n```')["defective"] is False
    assert parse_verdict("defective: TRUE because ...")["defective"] is True
    assert parse_verdict("I cannot tell") is None
    assert parse_verdict("") is None


def test_sample_tasks_is_seeded_and_complete():
    pos, neg = {"p1", "p2"}, {f"n{i}" for i in range(50)}
    a, b = sample_tasks(pos, neg, 10, seed=1), sample_tasks(pos, neg, 10, seed=1)
    assert a == b and len(a) == 12 and pos <= set(a)
    assert sample_tasks(pos, neg, 10, seed=2) != a


def test_bootstrap_ci_brackets_point():
    pos, neg = {f"p{i}" for i in range(20)}, {f"n{i}" for i in range(60)}
    predicted = {f"p{i}" for i in range(10)} | {f"n{i}" for i in range(6)}
    out = bootstrap_ci(pos, neg, predicted, n=500, seed=0)
    assert out["point"]["recall"] == 0.5
    lo, hi = out["recall_ci"]
    assert lo <= 0.5 <= hi and lo < hi
