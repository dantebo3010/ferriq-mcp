# Changelog

## [0.2.0] - Unreleased

### Added

- A `flow` tool group with `flow_validate`: checks a circuit against a list
  of facts, reports each as PASS, FAIL, ERROR or SKIPPED, says which of five
  properties the passing facts establish, and returns a contract that can be
  saved as `<name>.flow.json`. Not loaded by default; use `--tools flow,...`
  or `--tools all`.
- The `ferriq-flow` command (`validate`, `check`) to re-run contracts in CI,
  a pre-commit hook, an opt-in pytest plugin (`pytest --ferriq-flow`), and
  `ferriq_mcp.flow.testing.assert_contract`.
- The contract JSON Schema, example contracts, a `ferriq-flow` skill, docs,
  and the mutation-study and overhead scripts in `bench/`.
- 70 eval cases for the flow group (FMCP-201 to FMCP-270), their checks in
  the scorer, `ferriq-flow check` replay, and a scorer self-test.

### Changed

- `grounding/no_tool_needed` also forbids `flow_validate`.
- `score.py` takes several runs files and prints them side by side.

## [0.1.0] - 2026-12-16

### Added

- First version: an MCP server with 12 tools in five groups (verify,
  simulate, hardware, tutor, unit-tests), and one skill per group.
- An evaluation set in `evals/`: 200 agent test cases with acceptance
  criteria, 158 of them with exact expected values, plus scripts to replay
  them against the server and to score an agent's runs.
- An agent harness in `evals/agent-harness/` that runs an assistant through
  the cases and grades its answers with an LLM judge.
- Releases publish to PyPI and the MCP Registry from a `v*` tag.
