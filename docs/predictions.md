# Prediction Contracts (Canonical)

Two payloads, both published by `medtech-edge-analytics` (single writer per topic).

| Topic | Schema | Retained | When |
|---|---|---|---|
| `medtech/predictions/sepsis` | `schemas/predictions/predictions.schema.json` | no | After each successful inference |
| `medtech/predictions/status` | `schemas/predictions/prediction-status.schema.json` | yes | On change of service state |

## Semantics

- A prediction is published only when inference succeeded. When the model is missing or inference fails, the edge publishes `status: "degraded"` and no prediction. It never publishes a placeholder score.
- Consumers must treat `degraded` as "predictions unavailable". They must not keep showing the last risk score as current.
- `risk_level` bands: `LOW` < 30, `MODERATE` 30 to 70 inclusive, `HIGH` > 70 (`risk_score` is a percentage).
- `vitals_timestamp` and `vitals_version` link a prediction to the vitals payload that produced it (traceability).
- `version` is the contract version the publisher built against. Consumers accept the same MAJOR.

## Consumer usage

Same as vitals: pin by tag and commit in `contract-pin.json`, vendor the schema files unchanged, and validate in CI and at runtime.
