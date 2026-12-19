# Changelog

All notable changes to this contract repository are documented in this file.

The format is based on Keep a Changelog, and this project follows Semantic Versioning.

## [Unreleased]

### Compatibility
PATCH (documentation and release automation only)

### Added
- `docs/adr/0002-vitals-validity-ranges.md`: accepted shared physiological plausibility limits for vitals and the consumer reject rule. No schema change; the matching `minimum`/`maximum` keywords ship with the next contract release.

### Fixed
- `notify-consumers-on-release.yml` now also dispatches `contract-release-published` to `medtech-telemetry-cloud`, which vendors contract fixtures and was never notified.

### Changed
- `notify-consumers-on-release.yml` dispatches with `secrets.CD_PAT` instead of `CONSUMER_DISPATCH_TOKEN`, so every repo uses one secret name.

## [2.2.3] - 2026-12-17

### Compatibility
PATCH (documentation and schema description text only)

### Added
- `docs/standards-mapping.md`: informative mapping of vitals fields to FHIR Observation and LOINC, with Sepsis-3 references. No schema change.

### Changed
- `predictions.schema.json`: `risk_score` and `risk_level` descriptions state that the 30/70 cut-offs and values are illustrative, not clinically validated.
- `vitals.schema.json`: `sepsis_stage` description states the staging is simplified and illustrative, not a Sepsis-3 implementation. No structural change.

## [2.2.2] - 2026-12-17

### Compatibility
PATCH (metadata only)

### Fixed
- `schemas/vitals/vitals.schema-manifest.yml` still reported `current_version: "2.1.1"` since v2.2.0, so consumers vendoring the manifest failed their pin-vs-manifest tests. It now tracks `VERSION`, and `compatibility_guard.py` fails when the two differ.

## [2.2.1] - 2026-12-16

### Compatibility
PATCH (release automation only)

### Fixed
- `release.yml` now dispatches `notify-consumers-on-release.yml` after a real release. A release created with `GITHUB_TOKEN` does not fire the `release` event, so v2.2.0 notified no consumers. Test mode now dispatches as a dry run.

## [2.2.0] - 2026-12-16

### Compatibility
MINOR

### Added
- `schemas/predictions/predictions.schema.json`: payload for `medtech/predictions/sepsis` (single writer: edge-analytics).
- `schemas/predictions/prediction-status.schema.json`: retained payload for `medtech/predictions/status` (`ok` | `degraded`).
- Examples under `examples/predictions/` and `docs/predictions.md`.
- `compatibility_guard.py --all-schemas`: classifies every `schemas/<domain>/*.schema.json` against the base tag; a new schema is MINOR, a removed schema is BREAKING.

### Migration Notes
- The vitals schema is unchanged; vitals consumers need no change.
- edge-analytics must add `version` to both payloads and validate before publishing.
- Prediction consumers (telemetry-cloud, clinician-ui) should vendor the new schemas and pin `v2.2.0` in `contract-pin.json`.

## [2.1.2] - 2026-12-09

### Compatibility
PATCH (documentation-only)

### Added
- `CLAUDE.md` with branch, commit, PR and verification conventions for coding agents.

## [2.1.1] - 2026-05-10

### Compatibility
PATCH (documentation-only / repository-governance)

### Changed
- Adopted a canonical schema path at `schemas/vitals/vitals.schema.json`.
- Replaced version-per-file contract management with Git tags/releases as the immutable version record.
- Added CI compatibility classification checks to detect breaking changes, backward-compatible additions, and patch-only updates.
- Added release workflow validation for SemVer tags and changelog-backed release notes.

### Migration Notes
- No payload field migration is required for consumers already aligned to the latest schema shape.
- Consumers should update vendoring/pinning paths from `schemas/vitals/v2.x.json` to `schemas/vitals/vitals.schema.json` and pin by tag/commit.

[Unreleased]: https://github.com/chaithubk/medtech-telemetry-contract/compare/v2.2.1...HEAD
[2.2.1]: https://github.com/chaithubk/medtech-telemetry-contract/compare/v2.2.0...v2.2.1
[2.2.0]: https://github.com/chaithubk/medtech-telemetry-contract/compare/v2.1.1...v2.2.0
[2.1.1]: https://github.com/chaithubk/medtech-telemetry-contract/releases/tag/v2.1.1
