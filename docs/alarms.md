# Alarm Contracts (Canonical)

Three payloads with one writer per topic. This is an educational demo on synthetic data. It is not for clinical use and claims conformity with no alarm standard.

| Topic | Schema | Only writer | Retained | When |
|---|---|---|---|---|
| `medtech/alarms/state` | `schemas/alarms/alarm-state.schema.json` | `medtech-edge-analytics` | yes | On every change and as a heartbeat |
| `medtech/alarms/events` | `schemas/alarms/alarm-event.schema.json` | `medtech-edge-analytics` | no | Once per alarm transition |
| `medtech/alarms/ack` | `schemas/alarms/alarm-ack.schema.json` | `medtech-clinician-ui` | no | When a signed-in user acknowledges one alarm |

## States

| State | Meaning | Leaves when |
|---|---|---|
| `ACTIVE_UNACKED` | Condition present, nobody has acknowledged it | Acknowledged, or the condition clears |
| `ACTIVE_ACKED` | Condition present, acknowledged | The condition clears, which ends the alarm, or the patient gets clearly worse, which makes it `ACTIVE_UNACKED` again |
| `LATCHED_UNACKED` | Patient condition gone, still shown | Acknowledged, which ends the alarm, or the condition returns |

Technical alarms do not latch. They end when the fault is gone. An alarm that has ended is absent from the snapshot.

## Semantics

- `medtech/alarms/state` is the only source of current alarms. An empty `alarms` list means no alarm is present. A missing heartbeat means alarm monitoring is unavailable, never "no alarm".
- An acknowledgement is a request. The alarm is acknowledged when the state snapshot shows it. The result is also published as an `ACKNOWLEDGED` or `ACK_REJECTED` event.
- An alarm that alerts again keeps its `alarm_id`, has `ack: null` and sends another `RAISED` event, without a `CLEARED` before it.
- `condition` is an open code. A consumer must show a code it does not know, using its `priority`.
- `sequence` increases by one within a `writer_session_id`. State and events count separately. A gap in the event sequence means an event was lost.
- `actor_id` is a pseudonymous identifier, never a name.
- Alarm limits, delays and priorities are writer configuration and are not part of this contract.

## Consumer usage

Same as vitals: pin by tag and commit in `contract-pin.json`, vendor the schema files unchanged, and validate in CI and at runtime.
