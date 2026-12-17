---
name: ferriq-flow
description: Write, change or ship a quantum circuit with a contract that proves what it does. Use whenever you write or edit OpenQASM for a user, rewrite or optimise an existing circuit, or are asked whether a circuit is correct. Needs the ferriq MCP server with the flow tools (`--tools flow` or `--tools all`). Not for questions that only ask what a gate or circuit does.
---

# Writing circuits with a contract

You may write the circuit, but your own claim that it is correct is not
evidence. The contract is: a short list of facts that `flow_validate` checks
exactly, which the repository's CI re-runs on every change.

Skip this skill for plain questions ("what does H do?", "what is a Bell
state?"). Use the ordinary tools for those.

## The flow

1. Work out the behaviour the user asked for. If it's ambiguous in a way
   that changes the facts (which sign of a GHZ state, which qubit is most
   significant), ask.
2. Write or change the OpenQASM 2.0.
3. Write the behaviour as facts (below). Choose the facts from the request,
   not from what your circuit happens to do.
4. Call `flow_validate` once with the circuit and all the facts.
5. On FAIL, fix the circuit, not the facts, and call again. Change a fact
   only if the fact was wrong about the request, and tell the user you did.
6. On ERROR, say what couldn't be checked and why. Never report a value you
   worked out yourself in its place, and never call an ERROR a pass.
7. If the user keeps circuits in a repository, save the report's `contract`
   as `<name>.flow.json` beside `<name>.qasm`, with `circuit` set to the
   file name. Pass `options.circuit_path` and `options.intent` to have
   them filled in.
8. Tell the user the status, what the coverage establishes, what it does
   not, and where the contract is.

## Choosing facts

| The user wants | Use | Why |
| --- | --- | --- |
| A specific state | `state` | Fixes every amplitude up to global phase, signs included |
| A rewrite or optimisation of a circuit | `equivalent_to` with the original | Same action on every input, not just from 0...0 |
| A distribution, like a search succeeding | `probabilities` | Exactly what was asked; phases don't matter |
| Some outcomes ruled out | `never` | |
| An energy or a correlation | `expectation` | X or Y terms also pin some phases |

`probabilities` alone can't tell (|000>+|111>)/sqrt(2) from
(|000>-|111>)/sqrt(2). If the sign matters, use `state`, or add an
`expectation` of XXX (+1 for the plus sign, -1 for the minus sign).

Two circuits can prepare the same state from 0...0 and still be different
operations. For a rewrite, `state` is not enough: use `equivalent_to`.

## Reading the report

- `status` is PASS only if every required fact passed. FAIL means a fact
  was checked and is false. ERROR means something couldn't be checked.
  INCOMPLETE means a required fact was skipped.
- `coverage` has five properties: basis_distribution, selected_observables,
  relative_phase, target_state, unitary_equivalence. Each is ESTABLISHED,
  PARTIAL or NOT_ESTABLISHED.
- Claim only what is ESTABLISHED. If relative_phase is NOT_ESTABLISHED, don't
  say the circuit prepares the state; say it gives the right outcome
  probabilities. If unitary_equivalence is PARTIAL (11 to 20 qubits), say the
  circuits agreed on 12 random inputs, which makes equivalence very likely
  but not certain.
- Quote `does_not_establish` when the user asks whether the circuit is
  "correct".

## In CI

`ferriq-flow check` re-runs every `*.flow.json` in the repository and fails
on FAIL, ERROR, INCOMPLETE, or a governed circuit with no contract. Governed
folders are set under `[tool.ferriq-flow]` in pyproject.toml. Run it before
you say the work is done, if the project has it.

## Tips

- Qubit 0 is the rightmost bit in every bit string and Pauli string.
- Facts are checked on the state just before measurement, over all qubits.
- The default tolerance is 1e-6; exact simulation is good to about 1e-12.
- A typo in a fact's field is an ERROR, not ignored. Fix it.
