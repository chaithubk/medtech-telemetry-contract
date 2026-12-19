"""Bound classification in scripts/compatibility_guard.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "compatibility_guard", Path(__file__).resolve().parents[1] / "scripts" / "compatibility_guard.py"
)
guard = importlib.util.module_from_spec(_spec)
sys.modules["compatibility_guard"] = guard
_spec.loader.exec_module(guard)


def _classify(old: dict, new: dict) -> str:
    findings: list = []
    guard.compare_schema_nodes(
        {"properties": {"x": old}}, {"properties": {"x": new}}, "#", findings
    )
    return guard.classify(findings)


@pytest.mark.parametrize(
    "old,new,expected",
    [
        ({"type": "number", "minimum": 0}, {"type": "number", "minimum": 20}, "BREAKING"),
        ({"type": "number", "maximum": 100}, {"type": "number", "maximum": 90}, "BREAKING"),
        ({"type": "number"}, {"type": "number", "maximum": 300}, "BREAKING"),
        ({"type": "number", "minimum": 20}, {"type": "number", "minimum": 0}, "MINOR"),
        ({"type": "number", "maximum": 300}, {"type": "number", "maximum": 350}, "MINOR"),
        ({"type": "number", "minimum": 0}, {"type": "number"}, "MINOR"),
        ({"type": "number", "minimum": 0}, {"type": "number", "minimum": 0}, "PATCH"),
    ],
)
def test_bound_changes(old, new, expected):
    assert _classify(old, new) == expected
