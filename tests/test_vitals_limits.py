"""Boundary and rejection tests for the vitals validity limits (ADR 0002)."""

from __future__ import annotations

import copy
import json
import math
import re
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "vitals" / "vitals.schema.json"
EXAMPLE_PATH = ROOT / "examples" / "vitals" / "vitals.example.json"
ADR_PATH = ROOT / "docs" / "adr" / "0002-vitals-validity-ranges.md"

# Mirrors the ADR 0002 table. test_schema_matches_adr_table keeps this honest.
LIMITS = {
    "hr": (0, 300),
    "bp_sys": (0, 300),
    "bp_dia": (0, 200),
    "o2_sat": (0, 100),
    "temperature": (25, 45),
    "respiratory_rate": (0, 80),
    "wbc": (0.1, 500),
    "lactate": (0.1, 30),
    "creatinine": (0.1, 30),
    "sirs_score": (0, 4),
    "qsofa_score": (0, 3),
}
INTEGER_FIELDS = {"sirs_score", "qsofa_score"}

SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
VALIDATOR = Draft7Validator(SCHEMA)
EXAMPLE = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))


def _errors(payload: dict) -> list[str]:
    return [e.message for e in VALIDATOR.iter_errors(payload)]


def _with(field: str, value: float) -> dict:
    payload = copy.deepcopy(EXAMPLE)
    payload[field] = value
    return payload


def _step(field: str) -> float:
    return 1 if field in INTEGER_FIELDS else 0.01


def test_schema_is_valid_draft7():
    Draft7Validator.check_schema(SCHEMA)


def test_example_validates():
    assert _errors(EXAMPLE) == []


@pytest.mark.parametrize("field,limits", LIMITS.items())
def test_limits_are_inclusive_and_exact(field, limits):
    """Both bounds are accepted; the nearest value outside either bound is rejected."""
    lo, hi = limits
    step = _step(field)
    assert _errors(_with(field, lo)) == []
    assert _errors(_with(field, hi)) == []
    assert _errors(_with(field, lo - step))
    assert _errors(_with(field, hi + step))


def test_a_cardiac_arrest_is_a_valid_message():
    stopped = dict.fromkeys(("hr", "respiratory_rate", "o2_sat", "bp_sys", "bp_dia"), 0)
    assert _errors({**EXAMPLE, **stopped}) == []


def test_infinity_rejected():
    assert _errors(_with("hr", math.inf))
    assert _errors(_with("hr", -math.inf))


def test_nan_is_not_caught_by_the_schema():
    # Every comparison with NaN is false, so minimum/maximum cannot reject it. ADR 0002
    # still treats NaN as out of range: consumers must parse JSON strictly (reject the
    # NaN/Infinity tokens) or check math.isfinite before relying on the schema.
    assert _errors(_with("hr", math.nan)) == []


def test_schema_matches_adr_table():
    rows = re.findall(
        r"^\| `(\w+)` \| [^|]+ \| ([0-9.]+) \| ([0-9.]+) \|",
        ADR_PATH.read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    adr = {name: (float(lo), float(hi)) for name, lo, hi in rows}
    assert adr == {k: (float(lo), float(hi)) for k, (lo, hi) in LIMITS.items()}
    schema = {k: (float(p["minimum"]), float(p["maximum"])) for k, p in SCHEMA["properties"].items() if "maximum" in p}
    assert schema == adr
