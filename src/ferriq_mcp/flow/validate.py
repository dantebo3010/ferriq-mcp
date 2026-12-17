"""flow_validate: check a circuit against a list of facts and report coverage."""

from __future__ import annotations

import time

import ferriq

from .. import __version__
from ..qasm import ToolError, load
from .coverage import ESTABLISHED, PARTIAL, does_not_establish, establishes, profile
from .facts import (
    DEFAULT_TOLERANCE,
    ERROR,
    FAIL,
    PASS,
    SKIPPED,
    Check,
    FactError,
    Run,
    fact_id,
    normalize,
    phase_sensitive,
)

INCOMPLETE = "INCOMPLETE"
OPTION_KEYS = {"tolerance", "circuit_path", "reference_path", "intent", "contract_origin"}
ORIGINS = ("user", "agent", "template")


def versions() -> dict:
    return {
        "ferriq": getattr(ferriq, "__version__", "unknown"),
        "ferriq_mcp": __version__,
    }


def overall(checks: list[Check]) -> str:
    required = [c for c in checks if c.required]
    if not required:
        return ERROR
    if any(c.status == FAIL for c in required):
        return FAIL
    if any(c.status == ERROR for c in required):
        return ERROR
    if any(c.status == SKIPPED for c in required):
        return INCOMPLETE
    return PASS


def error_report(message: str, started: float) -> dict:
    return {
        "status": ERROR,
        "summary": f"ERROR: {message} Nothing was checked, so nothing about the circuit is established.",
        "error": message,
        "checks": [],
        "coverage": None,
        "versions": versions(),
        "seconds": round(time.perf_counter() - started, 4),
    }


def validate(
    circuit: str,
    expectations: list,
    reference: str | None = None,
    options: dict | None = None,
) -> dict:
    """Check `circuit` against every fact and return the full report. Never raises."""
    started = time.perf_counter()
    options = options or {}
    if not isinstance(options, dict):
        return error_report("'options' should be an object.", started)
    unknown = set(options) - OPTION_KEYS
    if unknown:
        return error_report(
            f"Unknown option {', '.join(sorted(map(repr, unknown)))}. "
            f"Options: {', '.join(sorted(OPTION_KEYS))}.",
            started,
        )
    default_tol = options.get("tolerance", DEFAULT_TOLERANCE)
    if isinstance(default_tol, bool) or not isinstance(default_tol, (int, float)) or default_tol <= 0:
        return error_report("options.tolerance should be a number greater than 0.", started)
    origin = options.get("contract_origin")
    if origin is not None and origin not in ORIGINS:
        return error_report(f"contract_origin should be one of {', '.join(ORIGINS)}.", started)
    if not isinstance(expectations, list) or not expectations:
        return error_report("Pass at least one fact in 'expectations'.", started)

    try:
        program = load(circuit)
    except ToolError as e:
        checks = [
            Check(
                i,
                fact_id(f, i),
                f.get("kind", "?") if isinstance(f, dict) else "?",
                _required(f),
                ERROR,
                message=f"The circuit could not be loaded: {e}",
            )
            for i, f in enumerate(expectations)
        ]
        return _report(checks, [None] * len(checks), None, options, started, circuit_error=str(e))

    if reference is not None:
        try:
            load(reference)
        except ToolError as e:
            reference_error = f"The reference circuit could not be loaded: {e}"
        else:
            reference_error = None
    else:
        reference_error = None

    run = Run(circuit, program, reference)
    checks: list[Check] = []
    clean_facts: list[dict | None] = []
    for i, raw in enumerate(expectations):
        cid = fact_id(raw, i)
        try:
            fact = normalize(raw, i, run.n, float(default_tol), reference is not None)
        except FactError as e:
            checks.append(Check(i, cid, _kind(raw), _required(raw), ERROR, message=f"Invalid fact: {e}"))
            clean_facts.append(None)
            continue
        clean_facts.append(fact)
        check = Check(
            i, cid, fact["kind"], fact.get("required", True), PASS, phase_sensitive=phase_sensitive(fact)
        )
        if "skip" in fact:
            check.status = SKIPPED
            check.message = f"Skipped: {fact['skip']}"
        elif fact["kind"] == "equivalent_to" and "circuit" not in fact and reference_error:
            check.status = ERROR
            check.message = reference_error
        else:
            try:
                status, method, detail = run.check(fact)
            except (ToolError, FactError) as e:
                check.status = ERROR
                check.message = str(e)
            except Exception as e:  # a bug or a simulator failure: report it, never guess
                check.status = ERROR
                check.message = f"{type(e).__name__}: {e}"
            else:
                check.status, check.method, check.detail = status, method, detail
        checks.append(check)

    notes = []
    if program.measurements:
        notes.append(
            "The circuit has measure statements. Facts are checked on the state just before "
            "measurement, over all qubits, not on the classical bits."
        )
    if reference is not None and not any(
        f and f["kind"] == "equivalent_to" and "circuit" not in f for f in clean_facts
    ):
        notes.append("A reference was passed, but no equivalent_to fact uses it, so it was not checked.")
    return _report(checks, clean_facts, program, options, started, notes=notes)


def _kind(raw) -> str:
    return raw.get("kind") if isinstance(raw, dict) and isinstance(raw.get("kind"), str) else "?"


def _required(raw) -> bool:
    return not (isinstance(raw, dict) and raw.get("required") is False)


def _report(checks, facts, program, options, started, circuit_error=None, notes=None) -> dict:
    status = overall(checks)
    cov = profile(checks, facts)
    counts = {s: sum(1 for c in checks if c.status == s) for s in (PASS, FAIL, ERROR, SKIPPED)}
    required = [c for c in checks if c.required]
    req_pass = sum(1 for c in required if c.status == PASS)
    est = establishes(cov)
    partial = [p for p, e in cov.items() if e["level"] == PARTIAL]

    if status == PASS:
        head = (
            "PASS: the 1 required check passed."
            if len(required) == 1
            else f"PASS: all {len(required)} required checks passed."
        )
    elif status == FAIL:
        failed = [c.id for c in required if c.status == FAIL]
        head = f"FAIL: {', '.join(failed)} disproved. The circuit does not meet its contract."
        errs = [c.id for c in required if c.status == ERROR]
        if errs:
            head += f" {', '.join(errs)} could not be checked."
    elif status == ERROR:
        errs = [c.id for c in required if c.status == ERROR]
        head = (
            f"ERROR: {', '.join(errs) if errs else 'no required fact'} could not be checked, so the contract "
            "is not met and no value should be reported in place of the missing results."
        )
    else:
        head = f"INCOMPLETE: {req_pass} of {len(required)} required checks passed; the rest were skipped."
    parts = [head]
    if circuit_error is None:
        lead = "Establishes" if status == PASS else "The facts that passed establish"
        parts.append(f"{lead}: " + (", ".join(est) if est else "nothing") + ".")
        if partial:
            parts.append("Partly establishes: " + ", ".join(partial) + ".")
        missing = [p for p, e in cov.items() if e["level"] != ESTABLISHED]
        if missing:
            parts.append("Does not establish: " + ", ".join(missing) + ".")

    report = {
        "status": status,
        "summary": " ".join(parts),
        "counts": counts,
        "checks": [c.as_dict() for c in checks],
        "coverage": cov,
        "does_not_establish": does_not_establish(cov),
    }
    if circuit_error is not None:
        report["error"] = f"The circuit could not be loaded: {circuit_error}"
    if program is not None:
        report["circuit"] = {
            "num_qubits": program.circuit.num_qubits,
            "gate_count": program.circuit.gate_count,
            "has_measurements": bool(program.measurements),
        }
    if notes:
        report["notes"] = notes
    report["contract"] = contract_for(facts, options)
    report["versions"] = versions()
    report["seconds"] = round(time.perf_counter() - started, 4)
    return report


def contract_for(facts: list[dict | None], options: dict) -> dict | None:
    """A contract file body for these facts, ready to save beside the circuit."""
    if any(f is None for f in facts):
        return None
    default_tol = options.get("tolerance", DEFAULT_TOLERANCE)
    exps = []
    for f in facts:
        f = dict(f)
        if f.get("tolerance") == default_tol:
            f.pop("tolerance")
        exps.append(f)
    contract = {
        "schema_version": 1,
        "circuit": options.get("circuit_path", "<path to the .qasm file, relative to this contract>"),
        "intent": options.get("intent", "<one line: what the circuit is for>"),
        "contract_origin": options.get("contract_origin", "agent"),
        "expectations": exps,
    }
    if options.get("reference_path"):
        contract["reference"] = options["reference_path"]
    if default_tol != DEFAULT_TOLERANCE:
        contract["options"] = {"tolerance": default_tol}
    return contract
