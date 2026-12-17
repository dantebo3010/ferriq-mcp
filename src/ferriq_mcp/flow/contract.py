"""Contract files: the facts a circuit must meet, saved beside it.

A contract is a small JSON file, by convention `<name>.flow.json` next to
`<name>.qasm`:

    {
      "schema_version": 1,
      "circuit": "ghz3.qasm",
      "intent": "Three-qubit GHZ state (|000> + |111>)/sqrt(2)",
      "contract_origin": "user",
      "expectations": [
        {"kind": "state", "values": {"000": 0.70710678, "111": 0.70710678}}
      ]
    }

Paths are relative to the contract file. The contract is the source of
truth: a report from running it is evidence for that run only, so nothing is
cached or signed and a Ferriq upgrade simply re-runs it.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

from .validate import ORIGINS, error_report, validate

SUFFIX = ".flow.json"
SCHEMA_VERSION = 1
TOP_LEVEL = {
    "$schema",
    "schema_version",
    "circuit",
    "intent",
    "contract_origin",
    "expectations",
    "reference",
    "options",
}
OPTIONS = {"tolerance"}


class ContractError(ValueError):
    """A contract file that can't be read or doesn't follow the format."""


@dataclass
class Contract:
    path: Path
    circuit_path: Path
    expectations: list
    intent: str | None = None
    contract_origin: str | None = None
    reference_path: Path | None = None
    tolerance: float | None = None

    def circuit_text(self) -> str:
        return _read(self.circuit_path, "circuit")

    def reference_text(self) -> str | None:
        return _read(self.reference_path, "reference") if self.reference_path else None


def _read(path: Path, what: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ContractError(f"The {what} file {path} does not exist.") from None
    except OSError as e:
        raise ContractError(f"Couldn't read the {what} file {path}: {e}") from None


def load_contract(path: str | Path) -> Contract:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ContractError(f"{path} does not exist.") from None
    except json.JSONDecodeError as e:
        raise ContractError(f"{path} is not valid JSON: {e}") from None
    if not isinstance(data, dict):
        raise ContractError(f"{path}: a contract should be a JSON object.")
    unknown = set(data) - TOP_LEVEL
    if unknown:
        raise ContractError(
            f"{path}: unknown field {', '.join(sorted(map(repr, unknown)))}. "
            f"Fields: {', '.join(sorted(TOP_LEVEL - {'$schema'}))}."
        )
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ContractError(f"{path}: schema_version should be {SCHEMA_VERSION}.")
    circuit = data.get("circuit")
    if not isinstance(circuit, str) or not circuit.strip():
        raise ContractError(f"{path}: 'circuit' should be the .qasm file's path, relative to the contract.")
    exps = data.get("expectations")
    if not isinstance(exps, list) or not exps:
        raise ContractError(f"{path}: 'expectations' should be a non-empty list of facts.")
    origin = data.get("contract_origin")
    if origin is not None and origin not in ORIGINS:
        raise ContractError(f"{path}: contract_origin should be one of {', '.join(ORIGINS)}.")
    intent = data.get("intent")
    if intent is not None and not isinstance(intent, str):
        raise ContractError(f"{path}: 'intent' should be a string.")
    options = data.get("options", {})
    if not isinstance(options, dict) or set(options) - OPTIONS:
        raise ContractError(f"{path}: 'options' takes only {', '.join(sorted(OPTIONS))}.")
    reference = data.get("reference")
    if reference is not None and (not isinstance(reference, str) or not reference.strip()):
        raise ContractError(f"{path}: 'reference' should be the path of a .qasm file.")
    base = path.parent
    return Contract(
        path=path,
        circuit_path=(base / circuit).resolve(),
        expectations=exps,
        intent=intent,
        contract_origin=origin,
        reference_path=(base / reference).resolve() if reference else None,
        tolerance=options.get("tolerance"),
    )


def run_contract(contract: Contract, circuit_override: str | Path | None = None) -> dict:
    """Run a contract. A problem with the files becomes an ERROR report, not an exception."""
    started = time.perf_counter()
    try:
        circuit_path = Path(circuit_override).resolve() if circuit_override else contract.circuit_path
        circuit = _read(circuit_path, "circuit")
        reference = contract.reference_text()
    except ContractError as e:
        report = error_report(str(e), started)
    else:
        options = {}
        if contract.tolerance is not None:
            options["tolerance"] = contract.tolerance
        report = validate(circuit, contract.expectations, reference=reference, options=options)
        report.pop("contract", None)
    report["contract_file"] = str(contract.path)
    report["circuit_file"] = str(circuit_override or contract.circuit_path)
    if contract.intent:
        report["intent"] = contract.intent
    if contract.contract_origin:
        report["contract_origin"] = contract.contract_origin
    return report
