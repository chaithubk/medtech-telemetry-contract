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
        ({"type": "number"}, {"type": "number", "maximum": 300}, "BREAKING"),
        ({"type": "number", "minimum": 20}, {"type": "number", "minimum": 0}, "MINOR"),
        ({"type": "number", "minimum": 0}, {"type": "number"}, "MINOR"),
        ({"type": "number", "minimum": 0}, {"type": "number", "minimum": 0}, "PATCH"),
    ],
)
def test_bound_changes(old, new, expected):
    assert _classify(old, new) == expected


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
