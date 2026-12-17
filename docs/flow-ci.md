# Running circuit contracts in CI

Installing ferriq-mcp also installs the `ferriq-flow` command.
`ferriq-flow check` finds every `*.flow.json` under the given folders (default
`.`), runs each against its circuit, and lists governed circuits that have no
contract. It exits 0 when everything passes and 1 otherwise (2 for a usage or
configuration error). The contract format is in
[flow-contract-format.md](flow-contract-format.md).

## Which circuits must have a contract

Add to `pyproject.toml`:

```toml
[tool.ferriq-flow]
governed = ["circuits/**/*.qasm"]
exclude = ["circuits/scratch/**"]
```

or the same keys, without the table header, in `ferriq-flow.toml`. The file
is found by walking up from the current folder, stopping at the repository
root. Without it, only existing contracts are checked. On Python 3.10,
reading the file needs `tomli`: install `ferriq-mcp[flow]`.

## What CI does not catch

`ferriq-flow check` re-runs the contracts that are in the repository. If a
change weakens a contract or deletes it together with its circuit, the check
still passes; a governed circuit only fails the check when its contract is
missing and the circuit is not. Review changes to `*.flow.json` files like
any other change to tests.

## GitHub Actions

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: "3.13"
- run: pip install ferriq-mcp
- run: ferriq-flow check --report flow-report.json
- uses: actions/upload-artifact@v4
  if: always()
  with:
    name: flow-report
    path: flow-report.json
```

## pre-commit

```yaml
- repo: https://github.com/glanzz/ferriq-mcp
  rev: v0.2.0
  hooks:
    - id: ferriq-flow-check
```

## pytest

The plugin is opt-in, so installing ferriq-mcp never adds tests to a project
by surprise. With `pytest --ferriq-flow`, or `ferriq_flow = true` under
`[tool.pytest.ini_options]`, every `*.flow.json` in the test paths is
collected as a test that fails, with the report, unless the contract passes.
In your own tests:

```python
from ferriq_mcp.flow.testing import assert_contract

def test_ghz():
    assert_contract("circuits/ghz.flow.json")
```
