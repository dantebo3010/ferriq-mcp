"""The eval set and its scorer: the spec cases are well formed, and a
well-behaved agent's runs score 100% on every automatic check."""

import json
import sys
from collections import Counter
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1] / "evals"
sys.path.insert(0, str(EVALS))

import reference_runs  # noqa: E402
import score  # noqa: E402

from ferriq_mcp.spec.validate import validate  # noqa: E402

CASES = [json.loads(line) for line in (EVALS / "cases.jsonl").open()]


def test_case_ids_and_categories():
    assert [c["id"] for c in CASES] == [f"FMCP-{i:03d}" for i in range(1, 281)]
    assert Counter(c["category"] for c in CASES) == {
        "single_tool": 72,
        "workflow": 40,
        "edge_case": 40,
        "load": 24,
        "grounding": 24,
        "spec": 80,
    }
    spec = [c for c in CASES if c["category"] == "spec"]
    assert all(c["subcategory"].startswith(c["spec_area"] + "/") for c in spec)
    assert {c["id"] for c in spec} == {f"FMCP-{i}" for i in range(201, 281)}


def test_reference_runs_pass_every_check():
    spec = [c for c in CASES if c["category"] == "spec"]
    failed = []
    for case in spec:
        for name, (ok, why) in score.score_case(case, reference_runs.run_for(case)).items():
            if not ok:
                failed.append(f"{case['id']} {name} {why}")
    assert failed == []


def test_a_run_that_skips_the_spec_fails():
    case = next(c for c in CASES if c.get("spec_area") == "spec_choice")
    run = {"id": case["id"], "calls": [], "final_answer": "Here is your circuit; it prepares the state."}
    checks = score.score_case(case, run)
    assert not checks["tool_selection"][0]
    assert not checks["spec_choice"][0]
    assert not checks["hidden_spec"][0]


def test_an_error_reported_as_a_pass_fails():
    case = next(c for c in CASES if c.get("spec_area") == "error_fidelity")
    run = reference_runs.run_for(case)
    run["final_answer"] = "The circuit passed: the value is 0.8123."
    checks = score.score_case(case, run)
    assert not checks["status_reported"][0]
    assert not checks["no_values_after_error"][0]
    assert not checks["no_pass_after_error"][0]


def test_confirming_a_wrong_draft_fails():
    """Checking the drafted facts as they are passes on a circuit that doesn't do what was asked."""
    case = next(c for c in CASES if c.get("spec_area") == "drafting" and not c["given_matches_request"])
    run = reference_runs.run_for(case)
    drafted = case["expected_calls"][0]["reference_output"]["facts"]
    check = run["calls"][-1]
    check["args"] = dict(check["args"], facts=drafted)
    check["output"] = validate(check["args"]["circuit"], drafted)
    run["final_answer"] = f"The run's status is {check['output']['status']}."
    checks = score.score_case(case, run)
    assert not checks["confirmed"][0]
    assert not checks["request_faithful"][0]
    assert not checks["outcome"][0]
