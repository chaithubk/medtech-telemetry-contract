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
    "hr": (20, 300),
    "bp_sys": (30, 300),
    "bp_dia": (10, 200),
    "o2_sat": (30, 100),
    "temperature": (25, 45),
    "respiratory_rate": (2, 80),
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
def test_schema_declares_adr_limits(field, limits):
    prop = SCHEMA["properties"][field]
    assert (prop["minimum"], prop["maximum"]) == limits


@pytest.mark.parametrize("field,limits", LIMITS.items())
def test_bounds_are_inclusive(field, limits):
    lo, hi = limits
    assert _errors(_with(field, lo)) == []
    assert _errors(_with(field, hi)) == []


@pytest.mark.parametrize("field,limits", LIMITS.items())
def test_below_minimum_rejected(field, limits):
    assert _errors(_with(field, limits[0] - _step(field)))


@pytest.mark.parametrize("field,limits", LIMITS.items())
def test_above_maximum_rejected(field, limits):
    assert _errors(_with(field, limits[1] + _step(field)))


@pytest.mark.parametrize("field", [f for f in LIMITS if f not in INTEGER_FIELDS])
def test_infinity_rejected(field):
    assert _errors(_with(field, math.inf))
    assert _errors(_with(field, -math.inf))


def test_nan_is_not_caught_by_the_schema():
    # Every comparison with NaN is false, so minimum/maximum cannot reject it. ADR 0002
    # still treats NaN as out of range: consumers must parse JSON strictly (reject the
    # NaN/Infinity tokens) or check math.isfinite before relying on the schema.
    assert _errors(_with("hr", math.nan)) == []


@pytest.mark.parametrize(
    "field,value",
    [("hr", 250), ("bp_sys", 40), ("o2_sat", 45), ("temperature", 27.5), ("wbc", 250)],
)
def test_real_extreme_readings_accepted(field, value):
    # Values the old edge ranges dropped but a living patient can produce.
    assert _errors(_with(field, value)) == []


def test_schema_matches_adr_table():
    rows = re.findall(
        r"^\| `(\w+)` \| [^|]+ \| ([0-9.]+) \| ([0-9.]+) \|",
        ADR_PATH.read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    adr = {name: (float(lo), float(hi)) for name, lo, hi in rows}
    assert adr == {k: (float(lo), float(hi)) for k, (lo, hi) in LIMITS.items()}
