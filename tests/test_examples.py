"""Published examples must be payloads a consumer pinned to this release accepts."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
EXAMPLES = sorted((ROOT / "examples").glob("*/*.example.json"))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_example_declares_current_version(path):
    example = json.loads(path.read_text(encoding="utf-8"))
    declared = {k: v for k, v in example.items() if k in ("version", "vitals_version")}
    assert declared and set(declared.values()) == {VERSION}
