import json
from pathlib import Path

import pytest

jsonschema = pytest.importorskip("jsonschema")

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schema" / "flow-contract-v1.schema.json").read_text())


def test_schema_is_valid():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)


@pytest.mark.parametrize(
    "path", sorted((ROOT / "examples" / "flow").rglob("*.flow.json")), ids=lambda p: p.name
)
def test_examples_match_schema(path):
    jsonschema.validate(json.loads(path.read_text()), SCHEMA)


@pytest.mark.parametrize(
    "fact",
    [
        {"kind": "state", "values": {"00": 1}, "tolerence": 1e-3},
        {"kind": "probabilities", "values": {"00": 2}},
        {"kind": "nope"},
        {"kind": "expectation", "observable": [{"pauli": "ZQ"}], "value": 1},
    ],
)
def test_schema_rejects_bad_facts(fact):
    body = {"schema_version": 1, "circuit": "a.qasm", "expectations": [fact]}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(body, SCHEMA)
