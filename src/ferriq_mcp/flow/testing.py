"""Use a contract from a test suite, so a test can't drift from the contract.

    from ferriq_mcp.flow.testing import assert_contract

    def test_ghz():
        assert_contract("circuits/ghz3.flow.json")

Or let pytest collect every contract as a test: `pytest --ferriq-flow`, or
`ferriq_flow = true` under `[tool.pytest.ini_options]`.
"""

from __future__ import annotations

from pathlib import Path

from .contract import load_contract, run_contract
from .validate import PASS


class ContractFailed(AssertionError):
    def __init__(self, report: dict):
        self.report = report
        lines = [report["summary"]]
        for c in report.get("checks", []):
            if c["status"] != PASS:
                line = f"  {c['id']} ({c['kind']}): {c['status']}"
                lines.append(line + (f": {c['message']}" if c.get("message") else ""))
                if c.get("detail"):
                    lines.append(f"    {c['detail']}")
        super().__init__("\n".join(lines))


def assert_contract(path: str | Path, circuit: str | Path | None = None) -> dict:
    """Run a contract file and raise ContractFailed unless its status is PASS."""
    report = run_contract(load_contract(path), circuit_override=circuit)
    if report["status"] != PASS:
        raise ContractFailed(report)
    return report
