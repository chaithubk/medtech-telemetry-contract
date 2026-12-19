# ADR 0003: Consumer Contract Version Compatibility

- Status: Proposed
- Date: 2026-12-19
- Deciders: Contract maintainers

## Context

Every service pins the contract by tag in a `contract-pin.json`, but each one decides differently what to do with a payload `version` and how its own release number relates to the contract. Contract v3.0.0 narrowed the vitals bounds (BREAKING, ADR 0002); the services moved to it with different outcomes, and the platform needed a manual all-at-once bump (medtech-platform #76).

Audit of `main` on 2026-12-19:

| Service | Latest release | Payload `version` it emits | Rule when accepting a payload | Pin file | Release number vs contract |
|---|---|---|---|---|---|
| vitals-publisher | v2.3.0 | Pinned tag without `v` (`3.0.0`), read in `src/schema.py` | Producer only. Validates each outbound payload against the vendored schema; never reads a `version`. | `contracts/vitals/contract-pin.json` (`v3.0.0`) | Independent. Emits contract 3.x under service 2.x. `src/__init__.py` says `3.0.0`, the tag says `v2.3.0`. |
| edge-analytics | v2.5.0 | Vitals pin on vitals-derived output, predictions `PREDICTION_CONTRACT_VERSION` on `medtech/predictions/*` | Same MAJOR as pin, any MINOR/PATCH (`src/utils/contract_compat.py`, `is_compatible_version`). Also accepts legacy `M.N`. Mismatch: log error, raise, drop. | `contracts/vitals/contract-pin.json` (`v3.0.0`), duplicated in `contracts/VITALS_CONTRACT_VERSION.txt`; predictions pin `v2.2.0` | Independent. `__version__`/`pyproject.toml` say `0.1.0`; the tag is the release. |
| clinician-ui | v3.2.0 | Emits nothing on MQTT | No version check. The schema only requires `version` to match `^\d+\.\d+\.\d+$`. Any schema violation fails the vitals stream closed with a banner (`clinician_ui/contract.py`). | `contracts/contract-pin.json` (vitals `v3.0.0`, predictions `v2.2.0`) | Independent. `__version__` says `0.1.0`. |
| telemetry-cloud | none | Emits nothing | No version check. `version` is `Optional[str]` (`api/models/mqtt_payload.py`). | Test fixture only: `tests/fixtures/contracts/contract-pin.json`; no runtime pin | None. FastAPI app version is hardcoded `2.0.0` (`api/main.py`). |

Gaps this leaves:

- A payload from a newer MINOR is accepted by edge (same MAJOR), unseen by UI and cloud. A consumer can silently receive fields and relaxed limits its pinned schema does not describe.
- A MAJOR mismatch is rejected by edge by version, by UI by whichever schema keyword fails first, and not at all by cloud.
- The publisher moved to contract 3.0.0 under a service MINOR (v2.3.0). Nothing in the release says the wire contract changed MAJOR, so a deployer cannot tell from the service version that edge, UI and cloud must move too.
- Pin files differ in shape and path, and cloud has no runtime pin.

## Decision

### 1. One acceptance rule

A consumer accepts a payload only if all of these hold, comparing the payload `version` with its pinned contract version:

- `version` is a string matching `MAJOR.MINOR.PATCH` exactly (no `v` prefix, no two-part form, no pre-release suffix).
- `payload.MAJOR == pin.MAJOR`.
- `payload.MINOR <= pin.MINOR`.
- PATCH is ignored.

Examples with pin `3.1.4`: `3.1.0`, `3.1.9`, `3.0.2` accepted; `3.2.0`, `2.9.0`, `4.0.0`, `3.1`, `v3.1.0`, missing, non-string rejected.

Rationale: within a MAJOR, MINOR changes add fields or relax limits. A payload from a newer MINOR may carry values the pinned schema does not describe, so the consumer cannot vouch for it. An older MINOR is a subset of what the pin accepts. PATCH never changes the wire shape.

The version check runs before schema validation, so a MAJOR mismatch is reported as a version mismatch rather than as whichever schema keyword fails first.

Consequence for rollout: on a MINOR release, consumers bump their pin before producers. On a MAJOR release, producer and consumers cannot overlap; see section 3.

The legacy two-part form that edge accepts today is removed.

### 2. What happens to a rejected payload

Same for every consumer, and the same principle as ADR 0002: reject the whole message, never coerce or downgrade it.

- Do not process, store, forward or buffer the payload.
- Log once per distinct `(received_version, pin)` pair at ERROR, with the received version and the pin, then at most once per minute for repeats. Never log the payload body.
- Increment a rejection counter labelled `reason=version`.
- Edge: publish nothing for the message and report the rejection on `medtech/predictions/status` (it is the single writer of that topic).
- Cloud: write nothing to Postgres or InfluxDB; no new topic.
- UI: keep the last valid state until `DATA_STALE_TIMEOUT_MS` expires. A version rejection is not a schema violation and does not raise the fail-closed banner by itself.
- Producers (vitals-publisher) have nothing to reject. They emit exactly the pinned tag as `version` and keep validating against the vendored schema.

### 3. How service releases signal the contract

The service release number and the contract version stay independent: a service has its own SemVer for its own interface. Two things link them.

1. **Declared contract.** Every release declares the contract it was built against as `MAJOR.MINOR.PATCH`, in two places generated from the pin file, not typed by hand:
   - the container image label `org.medtech.contract.version`;
   - a `Contract: <version>` line in the GitHub Release notes.
   The platform and CI read the label, not the service version, to verify that the stack is consistent.
2. **MAJOR propagation.** A release that changes the pinned contract MAJOR is a service MAJOR bump, for producers and consumers alike. It changes what the service emits or rejects on the wire. Pin changes within a MAJOR follow the service's normal SemVer (PATCH for a PATCH or MINOR pin move with no code change; MINOR if behaviour is added).

History is not rewritten. publisher v2.3.0 and edge v2.5.0 keep their tags; the first release of each service under this rule that touches the pin follows it. The publisher `__version__` mismatch (`3.0.0` in source, `v2.3.0` tag) is fixed when the helper lands.

### 4. Shared helper and pin shape

- The rule lives in one small stdlib-only module, `contract_compat.py`, byte-identical in every Python consumer (publisher, edge, UI, cloud), exposing `parse_version(str)` and `is_accepted(payload_version, pin_version) -> bool`. It replaces edge's `is_compatible_version` and its manifest and upgrade-safety helpers where those only serve this check.
- The canonical copy and its test vectors (the examples in section 1) live in this repo and are vendored with the schema by each consumer's `vendor-telemetry-contract` workflow, so drift is caught by the existing contract drift check instead of by review. Vendored files are not hand-edited.
- Each consumer reads the pin from `contract-pin.json` (`tag`) at startup, strips the `v`, and fails to start if it cannot. The `0.0.0` fallback and the duplicate `VITALS_CONTRACT_VERSION.txt` in edge go away. Cloud gains a runtime pin file in place of its test-only fixture.
- Consumers that pin predictions separately keep one tag per contract area; the same rule applies to each.

## Consequences

- A payload from a producer ahead of its consumers is dropped and counted instead of half-understood. Operators see the cause in the rejection counter and edge status topic.
- Rollout order matters on MINOR releases (consumers first). The platform bump flow must respect it; this ADR does not change `cd-sync-images.yml`.
- Service MAJOR numbers will move with contract MAJORs. Publisher and edge will need a MAJOR on their next pin-changing release.
- The Python helper must be re-implemented if a non-Python consumer appears (the Stage 2 LVGL UI); the test vectors are the spec.
- Strictness on newer MINOR is the main trade-off. The alternative, accept any newer MINOR with a warning (today's edge behaviour), keeps availability higher but lets a consumer process values its schema never validated.

## Open questions for review

1. Strict `payload.MINOR <= pin.MINOR`, or accept newer MINOR with a warning?
2. Service MAJOR bump on a contract MAJOR change: required, or release-note declaration only?
3. Canonical helper in this repo and vendored (proposed), or copied per repo?
