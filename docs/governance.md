# Versioning, CI checks and releases

Moved from the root README.

## Versioning and Immutability

- The canonical schema file is mutable on `main`.
- Releases are immutable and identified by SemVer tags: `vMAJOR.MINOR.PATCH`.
- `VERSION` contains the next release version.
- `CHANGELOG.md` records release notes and compatibility class for each release.

Compatibility classes:

- `BREAKING`: removed/renamed fields, enum narrowing, type narrowing/change, or newly required fields.
- `MINOR`: backward-compatible additions or relaxations.
- `PATCH`: documentation-only or non-contract changes.


## CI Compatibility Governance

On pull requests, CI:

1. Validates the canonical schema and canonical example.
2. Compares the current schema against the latest released SemVer tag.
3. Detects removed/renamed fields, type changes, enum narrowing, and new required fields.
4. Classifies compatibility as `BREAKING`, `MINOR`, or `PATCH`.
5. Fails if `CHANGELOG.md` and `VERSION` do not match the detected compatibility impact.

## Release Workflow

Release workflow steps:

1. Read version from `VERSION`.
2. Ensure matching changelog entry exists.
3. Create and push tag `v<version>`.
4. Generate release notes from the matching changelog section.
5. Publish GitHub Release.

