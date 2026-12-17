import json
import subprocess
import sys

import pytest

from conftest import GHZ, GHZ_MINUS, S2
from ferriq_mcp.flow.cli import main, run_check
from ferriq_mcp.flow.contract import ContractError, load_contract, run_contract

STATE = {"kind": "state", "values": {"000": S2, "111": S2}}


def run_cli(*args) -> int:
    with pytest.raises(SystemExit) as e:
        main(list(args))
    return e.value.code


def test_load_and_run(write_contract):
    path = write_contract("ghz", GHZ, [STATE], intent="GHZ", contract_origin="user")
    c = load_contract(path)
    assert c.circuit_path.name == "ghz.qasm"
    r = run_contract(c)
    assert r["status"] == "PASS"
    assert r["intent"] == "GHZ" and r["contract_origin"] == "user"
    assert "contract" not in r  # a report is not a contract


@pytest.mark.parametrize(
    "body, message",
    [
        ({"schema_version": 2, "circuit": "a.qasm", "expectations": [STATE]}, "schema_version"),
        ({"schema_version": 1, "expectations": [STATE]}, "'circuit'"),
        ({"schema_version": 1, "circuit": "a.qasm", "expectations": []}, "expectations"),
        ({"schema_version": 1, "circuit": "a.qasm", "expectations": [STATE], "seed": 3}, "unknown field"),
        (
            {"schema_version": 1, "circuit": "a.qasm", "expectations": [STATE], "contract_origin": "me"},
            "origin",
        ),
        ({"schema_version": 1, "circuit": "a.qasm", "expectations": [STATE], "options": {"x": 1}}, "options"),
    ],
)
def test_invalid_contracts(tmp_path, body, message):
    path = tmp_path / "a.flow.json"
    path.write_text(json.dumps(body))
    with pytest.raises(ContractError, match=message):
        load_contract(path)


def test_not_json(tmp_path):
    path = tmp_path / "a.flow.json"
    path.write_text("{")
    with pytest.raises(ContractError, match="not valid JSON"):
        load_contract(path)


def test_missing_circuit_file_is_error(write_contract):
    path = write_contract("ghz", GHZ, [STATE])
    path.with_name("ghz.qasm").unlink()
    r = run_contract(load_contract(path))
    assert r["status"] == "ERROR"
    assert "does not exist" in r["error"]


def test_reference_and_options(write_contract, tmp_path):
    (tmp_path / "ref.qasm").write_text(GHZ)
    path = write_contract(
        "ghz",
        GHZ + "x q[1];\nx q[1];\n",
        [{"kind": "equivalent_to"}],
        reference="ref.qasm",
        options={"tolerance": 1e-9},
    )
    assert run_contract(load_contract(path))["status"] == "PASS"
    (tmp_path / "ref.qasm").write_text(GHZ_MINUS)
    assert run_contract(load_contract(path))["status"] == "FAIL"


def test_check_finds_failures_and_missing_contracts(tmp_path, write_contract):
    (tmp_path / "pyproject.toml").write_text(
        '[tool.ferriq-flow]\ngoverned = ["circuits/**/*.qasm"]\nexclude = ["circuits/scratch/**"]\n'
    )
    write_contract("circuits/ghz", GHZ, [STATE])
    (tmp_path / "circuits" / "orphan.qasm").write_text(GHZ)
    (tmp_path / "circuits" / "scratch").mkdir()
    (tmp_path / "circuits" / "scratch" / "try.qasm").write_text(GHZ)
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "ungoverned.qasm").write_text(GHZ)

    s = run_check([tmp_path])
    assert s["contracts"] == 1
    assert [p.endswith("orphan.qasm") for p in s["missing_contracts"]] == [True]
    assert s["status"] == "FAIL"

    (tmp_path / "circuits" / "orphan.qasm").unlink()
    assert run_check([tmp_path])["status"] == "PASS"

    (tmp_path / "circuits" / "ghz.qasm").write_text(GHZ_MINUS)  # a change breaks the contract
    s = run_check([tmp_path])
    assert s["status"] == "FAIL" and s["by_status"] == {"FAIL": 1}


def test_check_with_ferriq_flow_toml_and_invalid_contract(tmp_path, write_contract):
    (tmp_path / "ferriq-flow.toml").write_text('governed = ["*.qasm"]\n')
    write_contract("ghz", GHZ, [STATE])
    (tmp_path / "bad.flow.json").write_text('{"schema_version": 1}')
    s = run_check([tmp_path])
    assert s["status"] == "ERROR"
    assert s["by_status"] == {"PASS": 1, "ERROR": 1}


def test_check_skips_hidden_and_env_folders(tmp_path, write_contract):
    write_contract(".venv/pkg/x", GHZ_MINUS, [STATE])
    write_contract("node_modules/x", GHZ_MINUS, [STATE])
    write_contract("ok", GHZ, [STATE])
    assert run_check([tmp_path])["contracts"] == 1


def test_bad_config(tmp_path):
    (tmp_path / "ferriq-flow.toml").write_text('governed = "*.qasm"\n')
    assert run_cli("check", str(tmp_path)) == 2


def test_cli_exit_codes_and_report(tmp_path, write_contract, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = write_contract("ghz", GHZ, [STATE])
    assert run_cli("check") == 0
    assert "1 PASS" in capsys.readouterr().out
    assert run_cli("validate", "--contract", str(path)) == 0
    (tmp_path / "minus.qasm").write_text(GHZ_MINUS)
    assert run_cli("validate", "minus.qasm", "--contract", str(path)) == 1  # same contract, changed circuit
    assert "FAIL" in capsys.readouterr().out
    assert run_cli("validate", "minus.qasm", "--facts", '[{"kind": "never", "bitstrings": ["010"]}]') == 0
    assert run_cli("validate", "minus.qasm") == 2
    assert run_cli("check", "missing-folder") == 2

    (tmp_path / "ghz.qasm").write_text(GHZ_MINUS)
    assert run_cli("check", "--report", "report.json") == 1
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["status"] == "FAIL"
    assert report["results"][0]["checks"][0]["status"] == "FAIL"
    capsys.readouterr()
    assert run_cli("check", "--json") == 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAIL"


def test_check_never_edits_contracts(tmp_path, write_contract):
    path = write_contract("ghz", GHZ_MINUS, [STATE])
    before = path.read_bytes()
    run_check([tmp_path])
    assert path.read_bytes() == before


def test_command_line_entry_point():
    out = subprocess.run(
        [sys.executable, "-m", "ferriq_mcp.flow", "--version"], capture_output=True, text=True
    )
    assert out.stdout.startswith("ferriq-flow ")


def test_repository_examples_pass():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    s = run_check([root / "examples" / "flow"])
    assert s["status"] == "PASS", s
    assert s["contracts"] >= 5
