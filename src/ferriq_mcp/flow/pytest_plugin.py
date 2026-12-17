"""Collect *.flow.json contracts as pytest tests, when asked to.

Turn it on with `pytest --ferriq-flow`, or with `ferriq_flow = true` in the
pytest configuration. Off by default, so installing ferriq-mcp never adds
tests to a suite by surprise. Nothing beyond pytest is imported until the
plugin is turned on, so it costs other test suites nothing.
"""

from __future__ import annotations

import pytest

SUFFIX = ".flow.json"


def pytest_addoption(parser):
    parser.addoption("--ferriq-flow", action="store_true", help="run every *.flow.json contract as a test")
    parser.addini("ferriq_flow", "run every *.flow.json contract as a test", type="bool", default=False)


def _enabled(config) -> bool:
    return bool(config.getoption("--ferriq-flow") or config.getini("ferriq_flow"))


def pytest_collect_file(parent, file_path):
    if file_path.name.endswith(SUFFIX) and _enabled(parent.config):
        return ContractFile.from_parent(parent, path=file_path)
    return None


class ContractFile(pytest.File):
    def collect(self):
        yield ContractItem.from_parent(self, name="contract")


class ContractItem(pytest.Item):
    def runtest(self):
        from .contract import ContractError, load_contract, run_contract  # noqa: PLC0415
        from .testing import ContractFailed  # noqa: PLC0415
        from .validate import PASS  # noqa: PLC0415

        try:
            contract = load_contract(self.path)
        except ContractError as e:
            raise ContractFailed({"summary": f"ERROR: invalid contract: {e}", "checks": []}) from None
        report = run_contract(contract)
        if report["status"] != PASS:
            raise ContractFailed(report)

    def repr_failure(self, excinfo):
        from .testing import ContractFailed  # noqa: PLC0415

        if isinstance(excinfo.value, ContractFailed):
            return str(excinfo.value)
        return super().repr_failure(excinfo)

    def reportinfo(self):
        return self.path, None, f"ferriq-flow contract {self.path.name}"
