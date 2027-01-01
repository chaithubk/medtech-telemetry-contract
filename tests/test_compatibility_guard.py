"""Change classification in scripts/compatibility_guard.py."""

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
        ({"type": "number"}, {"type": "number", "maximum": 300}, "BREAKING"),
        ({"type": "number", "minimum": 20}, {"type": "number", "minimum": 0}, "MINOR"),
        ({"type": "number", "minimum": 0}, {"type": "number"}, "MINOR"),
        ({"type": "number", "minimum": 0}, {"type": "number", "minimum": 0}, "PATCH"),
    ],
)
def test_bound_changes(old, new, expected):
    assert _classify(old, new) == expected


@pytest.mark.parametrize(
    "old,new,expected",
    [
        # A constraint that appears rejects payloads that were valid before.
        ({"type": "string"}, {"type": "string", "enum": ["a"]}, "BREAKING"),
        ({"type": "string"}, {"type": "string", "pattern": "^a"}, "BREAKING"),
        ({"type": "string"}, {"type": "string", "minLength": 1}, "BREAKING"),
        ({"type": "string"}, {"type": "string", "maxLength": 9}, "BREAKING"),
        ({"type": "string"}, {"type": "string", "const": "a"}, "BREAKING"),
        ({"type": "number"}, {"type": "number", "exclusiveMinimum": 0}, "BREAKING"),
        ({"type": "number"}, {"type": "number", "multipleOf": 5}, "BREAKING"),
        ({}, {"type": "number"}, "BREAKING"),
        ({"type": "object"}, {"type": "object", "additionalProperties": False}, "BREAKING"),
        ({"type": "array"}, {"type": "array", "items": {"type": "string"}}, "BREAKING"),
        # A keyword the guard has never heard of.
        ({"type": "string"}, {"type": "string", "futureKeyword": 1}, "BREAKING"),
        ({"type": "string", "futureKeyword": 1}, {"type": "string"}, "BREAKING"),
        # Changed values.
        ({"pattern": "^a"}, {"pattern": "^b"}, "BREAKING"),
        ({"const": 1}, {"const": True}, "BREAKING"),
        ({"minLength": 1}, {"minLength": 2}, "BREAKING"),
        ({"minLength": 2}, {"minLength": 1}, "MINOR"),
        ({"maxLength": 9}, {"maxLength": 8}, "BREAKING"),
        ({"minimum": 0}, {"exclusiveMinimum": 0}, "BREAKING"),
        ({"enum": [1, None]}, {"enum": [1]}, "BREAKING"),
        ({"enum": ["a"]}, {"enum": ["a", "b"]}, "MINOR"),
        # Relaxations.
        ({"type": "string", "enum": ["a"]}, {"type": "string"}, "MINOR"),
        ({"type": "string", "pattern": "^a"}, {"type": "string"}, "MINOR"),
        ({"type": "number"}, {}, "MINOR"),
        ({"additionalProperties": False}, {}, "MINOR"),
        ({"additionalProperties": False}, {"additionalProperties": True}, "MINOR"),
        ({"required": ["a", "b"]}, {"required": ["a"]}, "MINOR"),
        # No effect on validation.
        ({}, {"additionalProperties": True}, "PATCH"),
        ({"type": "string", "description": "a"}, {"type": "string", "description": "b"}, "PATCH"),
        ({"type": "string"}, {"type": "string", "x-unit": "bpm"}, "PATCH"),
        ({"enum": ["a", "b"]}, {"enum": ["b", "a"]}, "PATCH"),
    ],
)
def test_constraint_changes(old, new, expected):
    assert _classify(old, new) == expected


@pytest.mark.parametrize(
    "branch,expected",
    [
        ({"type": "integer", "minimum": 5}, "BREAKING"),
        ({"type": "integer", "minimum": 0, "multipleOf": 10}, "BREAKING"),
        ({"type": "integer", "minimum": 0, "description": "reworded"}, "PATCH"),
    ],
)
def test_changes_inside_one_of(branch, expected):
    old = {"oneOf": [{"type": "integer", "minimum": 0}, {"type": "null"}]}
    assert _classify(old, {"oneOf": [branch, {"type": "null"}]}) == expected


_CLOSED = {"type": "object", "additionalProperties": False, "properties": {"a": {"type": "string"}}}
_OPEN = {"type": "object", "properties": {"a": {"type": "string"}}}


@pytest.mark.parametrize(
    "old,added,expected",
    [
        # Older consumers strip unknown fields at the top level only.
        (_CLOSED, {"b": {"type": "string"}}, "BREAKING"),
        (_OPEN, {"b": {"type": "string"}}, "MINOR"),
    ],
)
def test_new_optional_field_in_nested_object(old, added, expected):
    new = {**old, "properties": {**old["properties"], **added}}
    assert _classify(old, new) == expected


def test_new_optional_field_at_the_root_is_minor():
    old = {"type": "object", "additionalProperties": False, "properties": {"a": {"type": "string"}}}
    new = {**old, "properties": {**old["properties"], "b": {"type": "string"}}}
    findings: list = []
    guard.compare_schema_nodes(old, new, "schemas/x.schema.json#", findings)
    assert guard.classify(findings) == "MINOR"


def test_new_field_inside_array_items_is_breaking():
    # medtech/alarms/state keeps each alarm in a closed object under items.
    old = {"type": "array", "items": _CLOSED}
    new = {"type": "array", "items": {**_CLOSED, "properties": {**_CLOSED["properties"], "b": {"type": "string"}}}}
    assert _classify(old, new) == "BREAKING"


def test_property_named_like_an_annotation_is_compared():
    old = {"oneOf": [{"properties": {"description": {"type": "string"}}}]}
    new = {"oneOf": [{"properties": {"description": {"type": "integer"}}}]}
    assert _classify(old, new) == "BREAKING"


def _git(repo: Path, *args: str) -> None:
    import subprocess

    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def released_repo(tmp_path, monkeypatch):
    """A repo whose HEAD is tagged v1.0.0 with VERSION 1.0.0 and one schema."""
    (tmp_path / "schemas" / "vitals").mkdir(parents=True)
    (tmp_path / "schemas" / "vitals" / "vitals.schema.json").write_text("{}\n")
    (tmp_path / "VERSION").write_text("1.0.0\n")
    (tmp_path / "README.md").write_text("docs\n")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init")
    _git(tmp_path, "tag", "v1.0.0")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_docs_only_change_is_non_release(released_repo):
    (released_repo / "README.md").write_text("more docs\n")
    assert guard.is_non_release_change("v1.0.0", released_repo / "VERSION")


def test_schema_change_requires_governance(released_repo):
    (released_repo / "schemas" / "vitals" / "vitals.schema.json").write_text('{"type": "object"}\n')
    assert not guard.is_non_release_change("v1.0.0", released_repo / "VERSION")


def test_new_untracked_schema_requires_governance(released_repo):
    (released_repo / "schemas" / "labs").mkdir()
    (released_repo / "schemas" / "labs" / "labs.schema.json").write_text("{}\n")
    assert not guard.is_non_release_change("v1.0.0", released_repo / "VERSION")


def test_version_bump_requires_governance(released_repo):
    (released_repo / "VERSION").write_text("1.0.1\n")
    assert not guard.is_non_release_change("v1.0.0", released_repo / "VERSION")


def test_no_base_tag_requires_governance(released_repo):
    assert not guard.is_non_release_change(None, released_repo / "VERSION")
