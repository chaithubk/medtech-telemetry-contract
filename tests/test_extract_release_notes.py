import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "extract_release_notes.py"
spec = importlib.util.spec_from_file_location("extract_release_notes", SCRIPT)
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)

CHANGELOG = """# Changelog

## [1.1.0] - 2026-02-02

### Added
- new field

## [1.0.0] - 2026-01-01

### Added
- first schema
"""


def render(version: str, previous_tag: str | None) -> str:
    section = notes.extract_section(CHANGELOG, version)
    return notes.to_release_notes(section, version, "https://example.com/r", previous_tag)


def test_notes_hold_one_version_and_a_comparison_link():
    assert render("1.1.0", "v1.0.0") == (
        "## v1.1.0 - 2026-02-02\n\n### Added\n- new field\n\n"
        "**Full changelog:** [v1.0.0...v1.1.0](https://example.com/r/compare/v1.0.0...v1.1.0)\n"
    )


def test_first_release_has_no_comparison_link():
    assert "Full changelog" not in render("1.0.0", None)


def test_missing_version_is_an_error():
    with pytest.raises(ValueError, match="9.9.9"):
        notes.extract_section(CHANGELOG, "9.9.9")
