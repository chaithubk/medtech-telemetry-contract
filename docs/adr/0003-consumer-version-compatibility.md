# ADR 0003: Consumer Contract Version Compatibility

- Status: Accepted
- Date: 2026-12-19
- Deciders: Contract maintainers

## Context

Every service pins the contract in a `contract-pin.json`, but each treats the payload `version` differently: edge accepts any MINOR of its pinned MAJOR (`src/utils/contract_compat.py`), UI and cloud check nothing, and publisher v2.3.0 emits contract 3.0.0 under a service MINOR. After 3.0.0 the platform needed a manual all-at-once bump (medtech-platform #76).

## Decision

**One rule for every consumer: SemVer with a tolerant reader.** `version` must be strict `M.N.P`; PATCH is ignored. Compare with the pin (example pin `3.1.4`):

| Payload version | Outcome |
|---|---|
| `3.0.2`, `3.1.9` (same MAJOR, MINOR <= pin) | Accept, validate strictly |
| `3.2.0` (same MAJOR, newer MINOR) | Accept with a rate-limited warning; strip unknown top-level fields, then validate |
| `2.9.0`, `4.0.0` (other MAJOR) | Reject |
| `3.1`, `v3.1.0`, missing, not a string | Reject |

**Reject** means: drop the whole message, log (rate-limited, no payload body), count `reason=version`. Edge also reports it on `medtech/predictions/status`; UI keeps its last valid state; cloud writes nothing.

**Why strip unknown fields:** every schema sets `additionalProperties: false`, and UI and edge enforce it, so a field added in a newer MINOR would otherwise fail. Stripping applies only to a newer MINOR, only top-level, and known fields are still validated against the pinned schema. Schemas are unchanged. New MINOR fields must be optional (a new required field is already BREAKING in `scripts/compatibility_guard.py`).

**Helper:** one stdlib `contract_compat.py` plus shared test vectors (the table above), canonical in this repo and vendored into publisher, edge, UI and cloud by their vendor workflows, so the drift check covers it. Each consumer reads its pin from `contract-pin.json` and fails to start without it.

**Release rule**
- A release that changes the pinned contract MAJOR is a service MAJOR bump.
- Every release declares its contract in the OCI label `org.medtech.contract.version` and a `Contract: <version>` line in the release notes, both generated from the pin file.
- Platform should fail a grouped bump whose labels disagree on contract MAJOR (follow-up; `cd-sync-images.yml` is not changed here).

Existing tags stay as they are; the next pin-changing release of each service follows the rule.

## Consequences

- A producer one MINOR ahead keeps working; the warning shows a consumer pin is behind.
- Fields from a newer MINOR are ignored, not checked. Grouped deploys and the single device-os image keep that window short.
- Publisher and edge need a MAJOR on their next pin-changing release.
- Edge's legacy `M.N` acceptance, `0.0.0` pin fallback and `VITALS_CONTRACT_VERSION.txt` go away; cloud gains a runtime pin file.
- A non-Python consumer (Stage 2 LVGL UI) re-implements the helper from the test vectors.

## Alternatives considered

- Strict `MINOR <= pin`: rejects a producer one MINOR ahead, for little safety under grouped deploys.
- Release-notes declaration only: a deployer must read prose to learn the wire changed.
- Helper copied per repo: drifts; vendoring reuses the drift check.
