# Changelog

All notable changes to this contract repository are documented in this file.

The format is based on Keep a Changelog, and this project follows Semantic Versioning.

## [3.2.0] - 2026-12-26

### Compatibility
MINOR (five lower limits relaxed to 0; every payload valid against 3.1.0 stays valid)

### Changed
- `vitals.schema.json`: `minimum` is 0 for `hr` (was 20), `bp_sys` (30), `bp_dia` (10), `o2_sat` (30) and `respiratory_rate` (2). A 0 is a measurement: the sensor works and finds no heartbeat, breath or pulse. Before this, consumers rejected the whole message of a patient in cardiac arrest, so no HIGH alarm was raised.
- `docs/adr/0002-vitals-validity-ranges.md`: amendment with the options considered and the rule for faulty sensors.
- `docs/alarms.md`: an acknowledged alarm returns to `ACTIVE_UNACKED` when the patient gets clearly worse. No alarm schema change.

### Migration
- Producers: send 0 only when a working sensor finds nothing. For a disconnected sensor, withhold the sample.
- Consumers: update the pin. A consumer on 3.0 or 3.1 keeps rejecting these samples and stays blind to a cardiac arrest. Check that no code treats 0 as "missing", and do not feed such a sample to a model that was not developed for it.

## [3.1.0] - 2026-12-24

### Compatibility
MINOR (three new schemas; vitals and prediction schemas unchanged)

### Added
- `schemas/alarms/alarm-state.schema.json`: retained snapshot of every current alarm on `medtech/alarms/state`. Single writer: medtech-edge-analytics.
- `schemas/alarms/alarm-event.schema.json`: one message per alarm transition on `medtech/alarms/events`. Single writer: medtech-edge-analytics.
- `schemas/alarms/alarm-ack.schema.json`: acknowledgement request on `medtech/alarms/ack`. Single writer: medtech-clinician-ui.
- `docs/alarms.md` and `docs/adr/0004-alarm-ownership.md`: states, semantics and ownership.

### Migration
None for existing consumers. Services that use the alarm topics pin 3.1.0 and need matching broker ACL entries.

## [3.0.1] - 2026-12-19

### Compatibility
PATCH (tests, documentation and consumer helpers; no schema change)

### Changed
- `tests/`: limit tests collapsed to one parametrized case per field (69 -> 21 tests) with the same coverage.

### Added
- `docs/adr/0003-consumer-version-compatibility.md`: accepted tolerant-reader rule (same MAJOR accepted, newer MINOR with a warning) for consumers' payload `version`, the reject behaviour, and how service releases declare the contract. No schema change.
- `helpers/python/contract_compat.py` and `helpers/vectors/version-compat.json`: the consumer version-check helper and shared test vectors from ADR 0003, with tests in `tests/test_contract_compat_helper.py`.

## [3.0.0] - 2026-12-19

### Compatibility
BREAKING (numeric bounds narrowed on nine vitals fields; payloads that validated against 2.x can now be rejected)

### Changed
- `vitals.schema.json`: inclusive `minimum`/`maximum` on `hr` (20-300), `bp_sys` (30-300), `bp_dia` (10-200), `o2_sat` (30-100), `temperature` (25-45), `respiratory_rate` (2-80), `wbc` (0.1-500), `lactate` (0.1-30) and `creatinine` (0.1-30), exactly as in ADR 0002. Previously these had `minimum: 0` (`temperature` none) and only `o2_sat` had a maximum. `sirs_score` and `qsofa_score` already matched the ADR and are unchanged.
- `scripts/compatibility_guard.py`: a tightened or newly added `minimum`/`maximum` is classified BREAKING, a loosened or removed one MINOR. Before this, bound changes were invisible to the guard and would have been classed PATCH.
- `notify-consumers-on-release.yml` dispatches with `secrets.CD_PAT` instead of `CONSUMER_DISPATCH_TOKEN`, so every repo uses one secret name.

### Added
- `tests/`: boundary and out-of-range tests for every limit, an ADR-table-to-schema parity check, and guard bound-classification tests; run by the `Contract tests` CI job.
- `docs/adr/0002-vitals-validity-ranges.md`: accepted shared physiological plausibility limits for vitals and the consumer reject rule.

### Migration
- Producers: keep generated values inside the limits above.
- Consumers: reject the whole message when a value is outside a limit; do not clamp. Keep `_VITAL_RANGES` (edge-analytics) and `VITAL_RANGES` (telemetry-cloud) equal to the schema bounds.

### Fixed
- `notify-consumers-on-release.yml` now also dispatches `contract-release-published` to `medtech-telemetry-cloud`, which vendors contract fixtures and was never notified.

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
