# MedTech Telemetry Contract

> Educational project for learning and practising systems engineering, built on public standards with synthetic data only. Not a clinical device.

The single source of truth for the JSON Schemas that MedTech services use to exchange telemetry over MQTT. Each contract has one schema path that evolves on `main`. Released versions are immutable Git tags (`vMAJOR.MINOR.PATCH`) with GitHub Releases.

## Contracts

| Contract | Schema | Example | Docs |
|---|---|---|---|
| Vitals (`medtech/vitals/latest`) | `schemas/vitals/vitals.schema.json` | `examples/vitals/vitals.example.json` | [docs/vitals.md](docs/vitals.md) |
| Sepsis prediction (`medtech/predictions/sepsis`) | `schemas/predictions/predictions.schema.json` | `examples/predictions/predictions.example.json` | [docs/predictions.md](docs/predictions.md) |
| Prediction status (`medtech/predictions/status`) | `schemas/predictions/prediction-status.schema.json` | `examples/predictions/prediction-status.example.json` | [docs/predictions.md](docs/predictions.md) |
| Alarm state (`medtech/alarms/state`) | `schemas/alarms/alarm-state.schema.json` | `examples/alarms/alarm-state.example.json` | [docs/alarms.md](docs/alarms.md) |
| Alarm events (`medtech/alarms/events`) | `schemas/alarms/alarm-event.schema.json` | `examples/alarms/alarm-event.example.json` | [docs/alarms.md](docs/alarms.md) |
| Alarm acknowledgement (`medtech/alarms/ack`) | `schemas/alarms/alarm-ack.schema.json` | `examples/alarms/alarm-ack.example.json` | [docs/alarms.md](docs/alarms.md) |

## Use it from another repo

Pin a release tag (or commit SHA) and read the schema from that copy:

```bash
git submodule add https://github.com/chaithubk/medtech-telemetry-contract contracts/telemetry
cd contracts/telemetry && git checkout v2.1.0
```

Python and JavaScript examples are in [docs/consumer-guide.md](docs/consumer-guide.md).

## Changing a schema

Every schema change needs a `VERSION` bump and a `CHANGELOG.md` entry marked `BREAKING`, `MINOR` or `PATCH`. CI compares the schema with the latest release and fails if the entry does not match. Details are in [docs/governance.md](docs/governance.md).

```bash
ajv validate -s schemas/vitals/vitals.schema.json -d examples/vitals/vitals.example.json --spec=draft2020
python3 scripts/compatibility_guard.py --help
```

## More documentation

| Topic | Where |
|---|---|
| Folder layout | [docs/repository-structure.md](docs/repository-structure.md) |
| Using the contract, comparing versions | [docs/consumer-guide.md](docs/consumer-guide.md) |
| Versioning, CI checks, releases | [docs/governance.md](docs/governance.md) |
| Schema design and lifecycle | [docs/schema-design-strategy.md](docs/schema-design-strategy.md), [docs/contract-lifecycle.md](docs/contract-lifecycle.md) |
| FHIR, LOINC and Sepsis-3 mapping | [docs/standards-mapping.md](docs/standards-mapping.md) |
| Design decisions | [ADR 0001](docs/adr/0001-canonical-semver-and-notify-automation.md), [ADR 0004](docs/adr/0004-alarm-ownership.md) |

## License

Apache-2.0. See [LICENSE](LICENSE).
