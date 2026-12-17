import json

from conftest import GHZ, GHZ_MINUS, S2
from ferriq_mcp.flow.testing import ContractFailed, assert_contract

STATE = {"kind": "state", "values": {"000": S2, "111": S2}}


def _contract(folder, name, circuit):
    (folder / f"{name}.qasm").write_text(circuit)
    path = folder / f"{name}.flow.json"
    path.write_text(json.dumps({"schema_version": 1, "circuit": f"{name}.qasm", "expectations": [STATE]}))
    return path


def test_assert_contract(tmp_path):
    assert assert_contract(_contract(tmp_path, "ok", GHZ))["status"] == "PASS"
    try:
        assert_contract(_contract(tmp_path, "bad", GHZ_MINUS))
    except ContractFailed as e:
        assert "FAIL" in str(e) and e.report["status"] == "FAIL"
    else:
        raise AssertionError("expected ContractFailed")


def test_plugin_is_off_by_default(pytester):
    _contract(pytester.path, "bad", GHZ_MINUS)
    pytester.makepyfile("def test_nothing():\n    pass\n")
    pytester.runpytest().assert_outcomes(passed=1)


def test_plugin_collects_contracts(pytester):
    _contract(pytester.path, "ok", GHZ)
    _contract(pytester.path, "bad", GHZ_MINUS)
    result = pytester.runpytest("--ferriq-flow")
    result.assert_outcomes(passed=1, failed=1)
    result.stdout.fnmatch_lines(["*FAIL: fact?0? disproved*"])


def test_plugin_ini(pytester):
    _contract(pytester.path, "ok", GHZ)
    pytester.makeini("[pytest]\nferriq_flow = true\n")
    pytester.runpytest().assert_outcomes(passed=1)
