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

### 1. One acceptance rule: SemVer with a tolerant reader

A consumer applies this to the payload `version` and its pinned contract version:

- `version` must be a string matching `MAJOR.MINOR.PATCH` exactly (no `v` prefix, no two-part form, no pre-release suffix). Otherwise reject.
- `payload.MAJOR != pin.MAJOR`: reject.
- `payload.MAJOR == pin.MAJOR` and `payload.MINOR <= pin.MINOR`: accept and validate strictly against the pinned schema.
- `payload.MAJOR == pin.MAJOR` and `payload.MINOR > pin.MINOR`: accept with a rate-limited WARNING (once per distinct `(received_version, pin)` pair, then at most once per minute), and validate as below.
- PATCH is ignored.

Examples with pin `3.1.4`: `3.1.0`, `3.1.9`, `3.0.2` accepted; `3.2.0` accepted with a warning; `2.9.0`, `4.0.0`, `3.1`, `v3.1.0`, missing and non-string rejected.

Rationale: this is the tolerant-reader pattern used by schema registries (backward and forward compatibility modes) and protobuf: within a MAJOR the contract only adds optional fields or relaxes limits, so a consumer ignores what it does not know and rejects only a MAJOR break. Platform deploys all services in one grouped PR (`cd-sync-images.yml`) and device-os ships them in one image, so version skew is short and a strict MINOR gate would add rejections without adding safety. The version check runs before schema validation, so a MAJOR mismatch is reported as a version mismatch rather than as whichever schema keyword fails first.

**Interaction with `additionalProperties: false`.** Every schema in this repo (vitals, predictions, prediction-status) sets `additionalProperties: false`, and UI (`clinician_ui/contract.py`, fastjsonschema) and edge (`_ALLOWED` property list in `src/mqtt/mqtt_payload.py`) enforce it. Taken alone, that rejects every payload that carries a field added in a newer MINOR, which contradicts the tolerant rule. The ADR resolves it without changing the schemas:

- When `payload.MINOR > pin.MINOR`, the consumer drops unknown top-level properties (names absent from the pinned schema's `properties`) before validating, and logs their names in the warning. Known fields are still validated against the pinned schema, so a newer MINOR that relaxes a limit is rejected as an ordinary contract violation, not accepted unchecked.
- When `payload.MINOR <= pin.MINOR`, no stripping happens. An unknown field there is a producer fault and is rejected as today.
- `additionalProperties: false` stays in the schemas: it keeps same-version typos out, which matters for a producer's own pre-publish validation.
- Contract MINOR changes must only add optional properties. A new required property is already classed BREAKING by `scripts/compatibility_guard.py`.
- Nested objects are not stripped; none exist in the current schemas. A contract that adds one must say how consumers treat it.
- Cloud ignores unknown fields in its Pydantic models; it needs only the version check and its warning.

The legacy two-part form that edge accepts today is removed.

### 2. What happens to a rejected payload

Same for every consumer, and the same principle as ADR 0002: reject the whole message, never coerce or downgrade it.

- Do not process, store, forward or buffer the payload.
- Log at ERROR once per distinct `(received_version, pin)` pair, then at most once per minute, with the received version and the pin. Never log the payload body.
- Increment a rejection counter labelled `reason=version`.
- Edge: publish nothing for the message and report the rejection on `medtech/predictions/status` (it is the single writer of that topic).
- Cloud: write nothing to Postgres or InfluxDB; no new topic.
- UI: keep the last valid state until `DATA_STALE_TIMEOUT_MS` expires. A version rejection is not a schema violation and does not raise the fail-closed banner by itself.
- Producers (vitals-publisher) have nothing to reject. They emit exactly the pinned tag as `version` and keep validating against the vendored schema.

### 3. How service releases signal the contract

The service release number and the contract version stay independent SemVer lines, linked in two ways.

1. **Declared contract.** Every release declares the contract it was built against as `MAJOR.MINOR.PATCH`, in two places generated from the pin file, not typed by hand:
   - the OCI image label `org.opencontainers.image.version` stays the service version, and a new label `org.medtech.contract.version` carries the contract version;
   - a `Contract: <version>` line in the GitHub Release notes.
   Platform and device-os CI read the label, not the service version, to verify that the images they group agree on contract MAJOR.
2. **MAJOR propagation.** A release that changes the pinned contract MAJOR is a service MAJOR bump, for producers and consumers alike: it changes what the service emits or rejects on the wire. Pin moves within a MAJOR follow the service's normal SemVer.

Because platform groups the services in one PR and device-os builds one image, a contract MAJOR change ships as one coordinated set: every service takes its MAJOR bump in the same grouped bump, and the label check fails the grouped PR if the MAJORs differ. This ADR does not change `cd-sync-images.yml`; that check is a follow-up in platform.

History is not rewritten. publisher v2.3.0 and edge v2.5.0 keep their tags; the next pin-changing release of each service follows this rule. The publisher `__version__` mismatch (`3.0.0` in source, `v2.3.0` tag) is fixed when the helper lands.

### 4. Shared helper and pin shape

- The rule lives in one small stdlib-only module, `contract_compat.py`, byte-identical in every Python consumer (publisher, edge, UI, cloud), exposing `parse_version(str)` and `check_version(payload_version, pin_version)`, which returns `reject`, `accept` or `accept_newer_minor`. It replaces edge's `is_compatible_version` and its manifest and upgrade-safety helpers where those only serve this check.
- The canonical copy and its shared test vectors (the examples in section 1) live in this repo and are vendored with the schema by each consumer's `vendor-telemetry-contract` workflow, so drift is caught by the existing contract drift check instead of by review. Vendored files are not hand-edited.
- Each consumer reads the pin from `contract-pin.json` (`tag`) at startup, strips the `v`, and fails to start if it cannot. The `0.0.0` fallback and the duplicate `VITALS_CONTRACT_VERSION.txt` in edge go away. Cloud gains a runtime pin file in place of its test-only fixture.
- Consumers that pin predictions separately keep one tag per contract area; the same rule applies to each.

## Consequences

- A MAJOR-mismatched payload is dropped and counted instead of half-understood; operators see the cause in the rejection counter and the edge status topic.
- A producer one MINOR ahead of its consumers keeps working: new optional fields are ignored with a warning. The warning is the signal that a consumer pin is behind.
- A newer-MINOR payload is only as validated as the pinned schema allows: unknown fields are not checked at all. This is the accepted cost of the tolerant reader; the grouped deploy keeps the window short.
- Service MAJOR numbers move with contract MAJORs. Publisher and edge need a MAJOR on their next pin-changing release.
- The helper must be re-implemented if a non-Python consumer appears (the Stage 2 LVGL UI); the test vectors are the spec.
- Platform needs a follow-up check that grouped image labels agree on contract MAJOR.

## Alternatives considered

- Strict `payload.MINOR <= pin.MINOR`: safer per message, but rejects a producer that is one MINOR ahead, which grouped deploys make rare and short-lived. It buys little and costs availability.
- Release-notes declaration only, no service MAJOR bump: leaves deployers reading prose to learn the wire changed; the bump is machine-visible.
- Copying the helper per repo: drifts. Vendoring from this repo reuses the existing drift check.
