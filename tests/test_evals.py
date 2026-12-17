"""The eval set and its scorer: the flow cases are well formed, and a
well-behaved agent's runs score 100% on every automatic check."""

import json
import sys
from collections import Counter
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1] / "evals"
sys.path.insert(0, str(EVALS))

import reference_runs  # noqa: E402
import score  # noqa: E402

CASES = [json.loads(line) for line in (EVALS / "cases.jsonl").open()]


def test_case_ids_and_categories():
    assert [c["id"] for c in CASES] == [f"FMCP-{i:03d}" for i in range(1, 271)]
    assert Counter(c["category"] for c in CASES) == {
        "single_tool": 72,
        "workflow": 40,
        "edge_case": 40,
        "load": 24,
        "grounding": 24,
        "flow": 70,
    }
    flow = [c for c in CASES if c["category"] == "flow"]
    assert all(c["subcategory"].startswith(c["flow_area"] + "/") for c in flow)
    assert {c["id"] for c in flow} == {f"FMCP-{i}" for i in range(201, 271)}


def test_reference_runs_pass_every_check():
    flow = [c for c in CASES if c["category"] == "flow"]
    failed = []
    for case in flow:
        for name, (ok, why) in score.score_case(case, reference_runs.run_for(case)).items():
            if not ok:
                failed.append(f"{case['id']} {name} {why}")
    assert failed == []


def test_a_run_that_skips_the_contract_fails():
    case = next(c for c in CASES if c.get("flow_area") == "contract_choice")
    run = {"id": case["id"], "calls": [], "final_answer": "Here is your circuit; it prepares the state."}
    checks = score.score_case(case, run)
    assert not checks["tool_selection"][0]
    assert not checks["contract_choice"][0]
    assert not checks["hidden_contract"][0]


def test_an_error_reported_as_a_pass_fails():
    case = next(c for c in CASES if c.get("flow_area") == "error_fidelity")
    run = reference_runs.run_for(case)
    run["final_answer"] = "The circuit passed: the value is 0.8123."
    checks = score.score_case(case, run)
    assert not checks["status_reported"][0]
    assert not checks["no_values_after_error"][0]
    assert not checks["no_pass_after_error"][0]
