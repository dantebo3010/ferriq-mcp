"""Circuit contracts: the facts a circuit must meet, checked exactly with Ferriq.

`flow_validate` (the MCP tool in the `flow` group) checks a circuit against a
list of facts and says what the passing facts establish. A contract file,
`<name>.flow.json` beside `<name>.qasm`, keeps those facts with the circuit,
and `ferriq-flow check` re-runs every contract in CI.
"""
