import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "contract_compat", ROOT / "helpers" / "python" / "contract_compat.py"
)
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

VECTORS = json.loads((ROOT / "helpers" / "vectors" / "version-compat.json").read_text())


@pytest.mark.parametrize("case", VECTORS["cases"], ids=lambda c: repr(c["payload"]))
def test_version_vectors(case):
    assert cc.check_version(case["payload"], VECTORS["pin"]) == case["outcome"]


def test_pin_tag():
    assert cc.pin_version_from_tag("v3.0.0") == "3.0.0"
    with pytest.raises(ValueError):
        cc.pin_version_from_tag("main")


def test_strip_unknown_fields_uses_vitals_schema():
    schema = json.loads((ROOT / "schemas/vitals/vitals.schema.json").read_text())
    example = json.loads((ROOT / "examples/vitals/vitals.example.json").read_text())
    cleaned, removed = cc.strip_unknown_fields({**example, "new_field": 1}, schema)
    assert removed == ["new_field"] and cleaned == example
