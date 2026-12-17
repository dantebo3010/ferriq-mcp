"""Check a circuit against a contract: the facts it must meet, with a coverage report."""

from __future__ import annotations

from ..flow.validate import validate


def flow_validate(
    circuit: str,
    expectations: list[dict],
    reference: str | None = None,
    options: dict | None = None,
) -> dict:
    """Check a circuit against its contract: a list of facts it must meet.

    Use this before you present, save or ship a circuit you wrote or changed.
    Every fact is checked exactly on Ferriq's state vector and gets its own
    status:
    - PASS: the fact holds.
    - FAIL: the fact was checked and is false.
    - ERROR: the fact couldn't be checked (bad input, too large, invalid
      fact). Nothing is known about it; never report a value of your own in
      its place.
    - SKIPPED: the fact has a "skip" reason and wasn't run.
    The overall status is PASS only if every required fact passed; FAIL if any
    required fact failed; otherwise ERROR, or INCOMPLETE if one was skipped.

    `coverage` says what the passing facts establish, for five properties:
    basis_distribution, selected_observables, relative_phase, target_state and
    unitary_equivalence, each ESTABLISHED, PARTIAL or NOT_ESTABLISHED. Claim
    only what is ESTABLISHED. For example probabilities alone can't tell
    (|000>+|111>)/sqrt(2) from (|000>-|111>)/sqrt(2): use "state" for a target
    state and "equivalent_to" for a rewrite of an existing circuit.

    `contract` is the facts as a contract file body. Save it beside the
    circuit as <name>.flow.json, with "circuit" set to the .qasm path, so
    `ferriq-flow check` can re-run it in CI.

    Args:
        circuit: OpenQASM 2.0.
        expectations: The facts, as below. Each may also take "id" (a name),
            "required" (default true), "skip" (a reason) and "note".
        reference: OpenQASM 2.0 of a reference circuit, used by any
            {"kind": "equivalent_to"} fact that has no "circuit" of its own.
        options: Optional "tolerance" (default for facts without one, 1e-6),
            and "circuit_path", "reference_path", "intent", "contract_origin"
            ("user", "agent" or "template") to fill in the contract.

    Facts:
    - {"kind": "probabilities", "values": {"00": 0.5, "11": 0.5}}: these
      outcomes have these probabilities and all others 0.
    - {"kind": "never", "bitstrings": ["01", "10"]}: these outcomes have
      probability 0.
    - {"kind": "state", "values": {"00": 0.7071, "11": [0, 0.7071]}}: the
      final state up to global phase; an amplitude is a number or [re, im].
    - {"kind": "expectation", "observable": [{"pauli": "ZZ", "coeff": 1}],
      "value": 1.0}: the expectation value of a sum of Pauli strings.
    - {"kind": "equivalent_to", "circuit": "OPENQASM 2.0; ..."}: the same
      unitary as another circuit, up to global phase. Exact up to 10 qubits;
      from 11 to 20 qubits it compares 12 fixed random product states, which
      coverage reports as PARTIAL.
    Each fact can take "tolerance". Qubit 0 is the rightmost bit or letter.
    """
    return validate(circuit, expectations, reference=reference, options=options)


def register(server) -> None:
    server.tool()(flow_validate)
