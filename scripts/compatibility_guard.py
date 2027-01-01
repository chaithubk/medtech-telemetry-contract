#!/usr/bin/env python3
"""Classify contract compatibility and enforce version/changelog governance."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
CHANGELOG_HEADER_RE = re.compile(r"^## \[(?P<version>\d+\.\d+\.\d+)\] - \d{4}-\d{2}-\d{2}$")
COMPAT_LINE_RE = re.compile(r"^\s*(BREAKING|MINOR|PATCH|.*backward.*|.*documentation.*)$", re.IGNORECASE)

# Keywords that never affect validation. ``x-*`` extensions are treated the same way.
ANNOTATION_KEYWORDS = {
    "$comment",
    "$id",
    "$schemaVersion",
    "default",
    "description",
    "examples",
    "title",
}
# Keywords whose values are sub-schemas keyed by an arbitrary name, not by a keyword.
NAMED_SCHEMA_KEYWORDS = {"$defs", "definitions", "dependencies", "patternProperties", "properties"}
LOWER_BOUNDS = ("minimum", "exclusiveMinimum", "minLength", "minItems", "minProperties")
UPPER_BOUNDS = ("maximum", "exclusiveMaximum", "maxLength", "maxItems", "maxProperties")
# Keywords compare_schema_nodes has a dedicated rule for. Everything else goes
# through compare_other_constraints, which assumes the worst.
CLASSIFIED_KEYWORDS = {
    "additionalProperties",
    "enum",
    "properties",
    "required",
    "type",
    *LOWER_BOUNDS,
    *UPPER_BOUNDS,
}
# Independent assertions: dropping one can only accept more payloads.
RELAXED_WHEN_REMOVED = {
    "allOf",
    "anyOf",
    "const",
    "format",
    "multipleOf",
    "not",
    "oneOf",
    "pattern",
}


@dataclass
class Finding:
    kind: str
    path: str
    details: str


@dataclass
class ComparisonResult:
    compatibility: str
    findings: list[Finding]


def run_git_show(ref_path: str) -> str | None:
    try:
        out = subprocess.check_output(
            ["git", "show", ref_path],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        return out
    except subprocess.CalledProcessError:
        return None


def schemas_changed_since(tag: str, schemas_dir: str = "schemas") -> bool:
    """True if any file under ``schemas_dir`` differs from ``tag`` (working tree, incl. untracked)."""
    diff = subprocess.run(
        ["git", "diff", "--quiet", tag, "--", schemas_dir],
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if diff.returncode not in (0, 1):
        raise ValueError(f"Unable to diff {schemas_dir} against {tag}")
    untracked = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard", "--", schemas_dir],
        text=True,
    )
    return diff.returncode == 1 or bool(untracked.strip())


def is_non_release_change(base_tag: str | None, version_file: Path) -> bool:
    """A PR that changes no schema and keeps VERSION at the released tag needs no version bump.

    Docs, tooling and CI changes merged between releases fall here. Any schema
    change, or any VERSION change, still goes through full governance.
    """
    if not base_tag:
        return False
    base_version = base_tag[1:] if base_tag.startswith("v") else base_tag
    current_version = version_file.read_text(encoding="utf-8").strip()
    return current_version == base_version and not schemas_changed_since(base_tag)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_schema_from_tag(tag: str) -> dict[str, Any] | None:
    candidates = [
        f"{tag}:schemas/vitals/vitals.schema.json",
        f"{tag}:schemas/vitals/v2.1.json",
        f"{tag}:schemas/vitals/v2.0.json",
    ]
    for candidate in candidates:
        content = run_git_show(candidate)
        if content is not None:
            return json.loads(content)
    return None


def normalize_types(schema: dict[str, Any]) -> set[str]:
    if "type" in schema:
        t = schema["type"]
        if isinstance(t, list):
            return set(str(v) for v in t)
        return {str(t)}
    if "const" in schema:
        v = schema["const"]
        if v is None:
            return {"null"}
        if isinstance(v, bool):
            return {"boolean"}
        if isinstance(v, int):
            return {"integer"}
        if isinstance(v, float):
            return {"number"}
        if isinstance(v, str):
            return {"string"}
    if "enum" in schema and schema["enum"]:
        enum_types = set()
        for v in schema["enum"]:
            if v is None:
                enum_types.add("null")
            elif isinstance(v, bool):
                enum_types.add("boolean")
            elif isinstance(v, int):
                enum_types.add("integer")
            elif isinstance(v, float):
                enum_types.add("number")
            elif isinstance(v, str):
                enum_types.add("string")
        return enum_types
    for keyword in ("oneOf", "anyOf"):
        if keyword in schema and isinstance(schema[keyword], list):
            merged: set[str] = set()
            for item in schema[keyword]:
                if isinstance(item, dict):
                    merged |= normalize_types(item)
            if merged:
                return merged
    return set()


def schema_signature(schema: dict[str, Any]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    types = tuple(sorted(normalize_types(schema)))
    enum_values = tuple(sorted(str(v) for v in schema.get("enum", [])))
    return (types, enum_values)


def canonical(value: Any) -> str:
    """Stable text form of a JSON value (unlike ``==``, keeps ``1`` and ``true`` apart)."""
    return json.dumps(value, sort_keys=True)


def strip_annotations(node: Any) -> Any:
    """Drop keywords that do not affect validation, at every level of a schema."""
    if isinstance(node, list):
        return [strip_annotations(item) for item in node]
    if not isinstance(node, dict):
        return node
    stripped: dict[str, Any] = {}
    for key, value in node.items():
        if key in ANNOTATION_KEYWORDS or key.startswith("x-"):
            continue
        if key in NAMED_SCHEMA_KEYWORDS and isinstance(value, dict):
            stripped[key] = {name: strip_annotations(sub) for name, sub in value.items()}
        elif key in ("const", "enum"):
            stripped[key] = value  # data, not a schema
        else:
            stripped[key] = strip_annotations(value)
    return stripped


def compare_enum(old: dict[str, Any], new: dict[str, Any], path: str, findings: list[Finding]) -> None:
    if "enum" not in old and "enum" not in new:
        return
    if "enum" not in old:
        findings.append(Finding("breaking", path, f"Enum added: {new['enum']}"))
        return
    if "enum" not in new:
        findings.append(Finding("minor", path, f"Enum removed: was {old['enum']}"))
        return
    old_values = {canonical(v) for v in old["enum"]}
    new_values = {canonical(v) for v in new["enum"]}
    if old_values - new_values:
        findings.append(Finding("breaking", path, f"Enum narrowed: removed {sorted(old_values - new_values)}"))
    elif new_values - old_values:
        findings.append(Finding("minor", path, f"Enum expanded: added {sorted(new_values - old_values)}"))


def compare_additional_properties(
    old: dict[str, Any], new: dict[str, Any], path: str, findings: list[Finding]
) -> None:
    old_value = strip_annotations(old.get("additionalProperties", True))
    new_value = strip_annotations(new.get("additionalProperties", True))
    if canonical(old_value) == canonical(new_value):
        return
    kind = "minor" if new_value is True else "breaking"
    findings.append(Finding(kind, path, f"additionalProperties changed: {old_value} -> {new_value}"))


def compare_other_constraints(
    old: dict[str, Any], new: dict[str, Any], path: str, findings: list[Finding]
) -> None:
    """Fail safe on every keyword without a dedicated rule.

    An added or changed constraint is BREAKING, including one nested in a
    combinator such as ``oneOf``. Add a rule (and a test) to classify a
    keyword more precisely.
    """
    old = strip_annotations(old)
    new = strip_annotations(new)
    for keyword in sorted((old.keys() | new.keys()) - CLASSIFIED_KEYWORDS):
        if keyword not in old:
            findings.append(Finding("breaking", path, f"Constraint added: {keyword}"))
        elif keyword not in new:
            kind = "minor" if keyword in RELAXED_WHEN_REMOVED else "breaking"
            findings.append(Finding(kind, path, f"Constraint removed: {keyword}"))
        elif canonical(old[keyword]) != canonical(new[keyword]):
            findings.append(Finding("breaking", path, f"Constraint changed: {keyword}"))


def compare_bounds(old: dict[str, Any], new: dict[str, Any], path: str, findings: list[Finding]) -> None:
    """Classify changes to value, length and count limits.

    A tighter bound rejects payloads that were valid before (BREAKING); a looser
    bound accepts more (MINOR). A bound that appears is a tightening, one that
    disappears is a relaxation.
    """
    for keyword in LOWER_BOUNDS + UPPER_BOUNDS:
        old_bound = old.get(keyword)
        new_bound = new.get(keyword)
        if old_bound == new_bound:
            continue
        if old_bound is None:
            findings.append(Finding("breaking", path, f"Bound added: {keyword}={new_bound}"))
        elif new_bound is None:
            findings.append(Finding("minor", path, f"Bound removed: {keyword} was {old_bound}"))
        elif (new_bound > old_bound) == (keyword in LOWER_BOUNDS):
            findings.append(Finding("breaking", path, f"Bound narrowed: {keyword} {old_bound} -> {new_bound}"))
        else:
            findings.append(Finding("minor", path, f"Bound widened: {keyword} {old_bound} -> {new_bound}"))


def compare_schema_nodes(old: dict[str, Any], new: dict[str, Any], path: str, findings: list[Finding]) -> None:
    old_types = normalize_types(old)
    new_types = normalize_types(new)

    if old_types and new_types and not old_types.issubset(new_types):
        findings.append(
            Finding("breaking", path, f"Type narrowing/change: {sorted(old_types)} -> {sorted(new_types)}")
        )
    elif old_types and new_types and not new_types.issubset(old_types):
        findings.append(
            Finding("minor", path, f"Type widened: {sorted(old_types)} -> {sorted(new_types)}")
        )
    elif new_types and not old_types:
        findings.append(Finding("breaking", path, f"Type added: {sorted(new_types)}"))
    elif old_types and not new_types:
        findings.append(Finding("minor", path, f"Type removed: was {sorted(old_types)}"))

    compare_enum(old, new, path, findings)
    compare_bounds(old, new, path, findings)
    compare_additional_properties(old, new, path, findings)
    compare_other_constraints(old, new, path, findings)

    old_props = old.get("properties") if isinstance(old.get("properties"), dict) else {}
    new_props = new.get("properties") if isinstance(new.get("properties"), dict) else {}

    old_required = set(old.get("required", [])) if isinstance(old.get("required"), list) else set()
    new_required = set(new.get("required", [])) if isinstance(new.get("required"), list) else set()

    for name in sorted(old_props.keys() - new_props.keys()):
        findings.append(Finding("breaking", f"{path}/properties/{name}", "Removed field"))

    # Consumers on an older pin strip unknown fields at the top level only
    # (helpers/python/contract_compat.py, ADR 0003). Below the root, a closed
    # object (additionalProperties: false) rejects a field it does not know, and
    # with it the whole payload, so a new optional field there is BREAKING too.
    nested_closed = not path.endswith("#") and new.get("additionalProperties") is False
    added_props = sorted(new_props.keys() - old_props.keys())
    for name in added_props:
        if name in new_required:
            kind, details = "breaking", "New required field"
        elif nested_closed:
            kind, details = "breaking", "New optional field in a nested closed object"
        else:
            kind, details = "minor", "New optional field"
        findings.append(Finding(kind, f"{path}/properties/{name}", details))

    # Heuristic rename detection: removed + added field with similar signature in same object scope.
    removed = old_props.keys() - new_props.keys()
    if removed and added_props:
        removed_sigs = {name: schema_signature(old_props[name]) for name in removed}
        added_sigs = {name: schema_signature(new_props[name]) for name in added_props}
        for old_name, old_sig in removed_sigs.items():
            for new_name, new_sig in added_sigs.items():
                if old_sig == new_sig:
                    findings.append(
                        Finding(
                            "breaking",
                            f"{path}/properties/{old_name}",
                            f"Possible rename to '{new_name}'",
                        )
                    )

    new_required_fields = sorted(new_required - old_required)
    if new_required_fields:
        findings.append(
            Finding(
                "breaking",
                f"{path}/required",
                f"New required fields: {new_required_fields}",
            )
        )
    dropped_required_fields = sorted(old_required - new_required)
    if dropped_required_fields:
        findings.append(
            Finding(
                "minor",
                f"{path}/required",
                f"No longer required: {dropped_required_fields}",
            )
        )

    for name in sorted(old_props.keys() & new_props.keys()):
        compare_schema_nodes(old_props[name], new_props[name], f"{path}/properties/{name}", findings)


def list_current_schemas(root: Path = Path("schemas")) -> list[str]:
    return sorted(p.as_posix() for p in root.glob("*/*.schema.json"))


def list_schemas_at_tag(tag: str) -> list[str]:
    out = run_git_show(f"{tag}:schemas") or ""
    paths: list[str] = []
    for entry in out.splitlines()[1:]:
        domain = entry.strip().rstrip("/")
        if not domain:
            continue
        listing = run_git_show(f"{tag}:schemas/{domain}") or ""
        for name in listing.splitlines()[1:]:
            if name.strip().endswith(".schema.json"):
                paths.append(f"schemas/{domain}/{name.strip()}")
    return sorted(paths)


def compare_all_schemas(base_tag: str, findings: list[Finding]) -> None:
    """Compare every schemas/<domain>/*.schema.json against the same path at base_tag.

    A schema that is new since base_tag is a MINOR change (additive: no existing
    consumer is affected). A schema removed since base_tag is BREAKING.
    """
    current = set(list_current_schemas())
    previous = set(list_schemas_at_tag(base_tag))
    for path in sorted(current | previous):
        if path not in previous:
            findings.append(Finding("minor", path, "schema added"))
            continue
        if path not in current:
            findings.append(Finding("breaking", path, "schema removed"))
            continue
        old = json.loads(run_git_show(f"{base_tag}:{path}") or "{}")
        compare_schema_nodes(old, load_json(Path(path)), f"{path}#", findings)


def classify(findings: list[Finding]) -> str:
    if any(f.kind == "breaking" for f in findings):
        return "BREAKING"
    if any(f.kind == "minor" for f in findings):
        return "MINOR"
    return "PATCH"


def parse_semver(version: str) -> tuple[int, int, int]:
    m = SEMVER_RE.fullmatch(version.strip())
    if not m:
        raise ValueError(f"Invalid SemVer: {version}")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def semver_bump_class(old: str, new: str) -> str:
    old_v = parse_semver(old)
    new_v = parse_semver(new)
    if new_v <= old_v:
        raise ValueError(f"Version must increase: {old} -> {new}")
    if new_v[0] > old_v[0]:
        return "BREAKING"
    if new_v[1] > old_v[1]:
        return "MINOR"
    return "PATCH"


def extract_version_entry(changelog_text: str, version: str) -> str:
    lines = changelog_text.splitlines()
    in_target = False
    collected: list[str] = []
    for line in lines:
        header_match = CHANGELOG_HEADER_RE.match(line)
        if header_match:
            if in_target:
                break
            in_target = header_match.group("version") == version
            continue
        if in_target:
            collected.append(line)
    if not collected:
        raise ValueError(f"No changelog entry for version {version}")
    return "\n".join(collected)


def normalize_compat_label(text: str) -> str:
    upper = text.upper()
    if "BREAKING" in upper:
        return "BREAKING"
    if "MINOR" in upper or "BACKWARD" in upper:
        return "MINOR"
    if "PATCH" in upper or "DOC" in upper:
        return "PATCH"
    raise ValueError(f"Unable to parse compatibility label: {text}")


def extract_changelog_compat(entry_text: str) -> str:
    lines = [line.strip() for line in entry_text.splitlines() if line.strip()]
    for idx, line in enumerate(lines):
        if line.lower().startswith("### compatibility"):
            if idx + 1 < len(lines):
                return normalize_compat_label(lines[idx + 1])
    for line in lines:
        if COMPAT_LINE_RE.match(line):
            try:
                return normalize_compat_label(line)
            except ValueError:
                continue
    raise ValueError("Missing compatibility label in changelog entry")


def validate_schema_metadata(
    schema: dict[str, Any],
    detected_class: str,
    current_version: str,
    base_tag: str | None,
) -> None:
    """
    Validate that schema metadata (x-breaking-changes-from, x-contract-metadata, etc.)
    is consistent with detected breaking changes and declared compatibility.
    """
    # Check $schemaVersion matches current version
    schema_version = schema.get("$schemaVersion", "")
    if schema_version and schema_version != current_version:
        raise ValueError(
            f"Schema metadata mismatch: $schemaVersion={schema_version}, but current VERSION={current_version}"
        )

    # Check x-contract-metadata.version matches current version
    metadata = schema.get("x-contract-metadata", {})
    metadata_version = metadata.get("version", "")
    if metadata_version and metadata_version != current_version:
        raise ValueError(
            f"Schema metadata mismatch: x-contract-metadata.version={metadata_version}, but current VERSION={current_version}"
        )

    # Check x-contract-metadata.compatibility-class matches detected class
    declared_compat = metadata.get("compatibility-class", "")
    if declared_compat and declared_compat != detected_class:
        raise ValueError(
            f"Schema metadata mismatch: x-contract-metadata.compatibility-class={declared_compat}, but detected={detected_class}"
        )

    # If this is a BREAKING release, validate x-breaking-changes-from is populated
    if detected_class == "BREAKING":
        breaking_from = schema.get("x-breaking-changes-from", {})
        if not breaking_from or all(not v for v in breaking_from.values()):
            raise ValueError(
                "Schema declares BREAKING compatibility but x-breaking-changes-from is empty. "
                "Must document breaking changes from previous versions."
            )

    # If this is not a BREAKING release, x-breaking-changes-in-this-version should be empty
    if detected_class != "BREAKING":
        breaking_in_this = schema.get("x-breaking-changes-in-this-version", [])
        if breaking_in_this:
            raise ValueError(
                f"Schema declares {detected_class} compatibility but has entries in x-breaking-changes-in-this-version. "
                "Remove entries or reclassify as BREAKING."
            )


def validate_governance(
    detected_class: str,
    version_file: Path,
    changelog_file: Path,
    base_tag: str | None,
    schema: dict[str, Any] | None = None,
) -> None:
    current_version = version_file.read_text(encoding="utf-8").strip()
    parse_semver(current_version)

    changelog = changelog_file.read_text(encoding="utf-8")
    entry = extract_version_entry(changelog, current_version)
    changelog_class = extract_changelog_compat(entry)

    if changelog_class != detected_class:
        raise ValueError(
            f"Changelog compatibility mismatch: detected {detected_class}, changelog says {changelog_class}"
        )

    if base_tag:
        base_version = base_tag[1:] if base_tag.startswith("v") else base_tag
        bump = semver_bump_class(base_version, current_version)
        if bump != detected_class:
            raise ValueError(
                f"Version bump mismatch: base {base_version}, current {current_version}, bump={bump}, detected={detected_class}"
            )

    # Validate schema metadata consistency (new validation)
    if schema is not None:
        validate_schema_metadata(schema, detected_class, current_version, base_tag)


def print_report(result: ComparisonResult) -> None:
    print(f"Compatibility class: {result.compatibility}")
    if not result.findings:
        print("- No schema compatibility changes detected")
        return
    for finding in result.findings:
        print(f"- [{finding.kind.upper()}] {finding.path}: {finding.details}")


def validate_manifest_version(manifest_file: Path, version_file: Path) -> None:
    """The vitals manifest ships to consumers; its current_version must track VERSION."""
    current = version_file.read_text(encoding="utf-8").strip()
    text = manifest_file.read_text(encoding="utf-8")
    found = set(re.findall(r'^\s*current_version:\s*"?([0-9][^"\s]*)"?\s*$', text, flags=re.MULTILINE))
    if found != {current}:
        raise ValueError(
            f"Manifest {manifest_file} current_version={sorted(found) or 'missing'} does not match VERSION={current}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Contract compatibility guard")
    parser.add_argument(
        "--current-schema",
        default="schemas/vitals/vitals.schema.json",
        help="Path to current schema file (default: schemas/vitals/vitals.schema.json)",
    )
    parser.add_argument(
        "--base-tag",
        default="",
        help="Git tag to compare against (e.g., v2.1.0)",
    )
    parser.add_argument(
        "--manifest-file",
        default="schemas/vitals/vitals.schema-manifest.yml",
        help="Vitals manifest whose current_version must equal VERSION",
    )
    parser.add_argument(
        "--version-file",
        default="VERSION",
        help="Path to VERSION file",
    )
    parser.add_argument(
        "--changelog-file",
        default="CHANGELOG.md",
        help="Path to CHANGELOG file",
    )
    parser.add_argument(
        "--domain",
        default="vitals",
        help="Domain name for multi-domain support (e.g., vitals, predictions, labs)",
    )
    parser.add_argument(
        "--all-schemas",
        action="store_true",
        help="Compare every schemas/<domain>/*.schema.json against --base-tag and classify the release as a whole",
    )
    parser.add_argument(
        "--report-file",
        default="",
        help="Optional: write JSON report to file",
    )
    parser.add_argument(
        "--validate-metadata",
        action="store_true",
        help="Validate schema metadata declarations (x-breaking-changes-from, x-contract-metadata, etc.)",
    )
    args = parser.parse_args()

    current_schema = load_json(Path(args.current_schema))
    base_tag = args.base_tag.strip() or None

    findings: list[Finding] = []
    if base_tag and args.all_schemas:
        compare_all_schemas(base_tag, findings)
    elif base_tag:
        base_schema = load_schema_from_tag(base_tag)
        if base_schema is None:
            print(
                f"::error::Unable to load baseline schema from tag {base_tag}. Expected schemas/{args.domain}/{args.domain}.schema.json or legacy v2.x path.",
                file=sys.stderr,
            )
            return 1
        compare_schema_nodes(base_schema, current_schema, "#", findings)
    compatibility = classify(findings)
    result = ComparisonResult(compatibility=compatibility, findings=findings)

    if args.report_file:
        Path(args.report_file).write_text(
            json.dumps(
                {
                    "compatibility": result.compatibility,
                    "findings": [
                        {"kind": f.kind, "path": f.path, "details": f.details} for f in result.findings
                    ],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    print_report(result)

    try:
        if is_non_release_change(base_tag, Path(args.version_file)):
            print(
                f"No schema changes since {base_tag} and VERSION unchanged; "
                "skipping release governance (non-release change)."
            )
            if Path(args.manifest_file).exists():
                validate_manifest_version(Path(args.manifest_file), Path(args.version_file))
            return 0
        # Pass schema for metadata validation
        validate_governance(
            detected_class=result.compatibility,
            version_file=Path(args.version_file),
            changelog_file=Path(args.changelog_file),
            base_tag=base_tag,
            schema=current_schema if args.validate_metadata else None,
        )
        if Path(args.manifest_file).exists():
            validate_manifest_version(Path(args.manifest_file), Path(args.version_file))
    except ValueError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
