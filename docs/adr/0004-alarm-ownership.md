# ADR 0004: Alarm Ownership and Topics

- Status: Accepted
- Date: 2026-12-24
- Deciders: Contract maintainers

## Context

- The cloud raises its own alerts from vitals and predictions. The bedside UI raises none, so it can show no alarm for a patient the cloud has alerts for.
- The cloud's acknowledge route changes a cloud row only. The device never learns about it.
- The contract has no alarm payload, so each service would define its own.

## Decision

1. **medtech-edge-analytics is the only alarm authority.** It is the only writer of `medtech/alarms/state` and `medtech/alarms/events`.
2. **medtech-clinician-ui is the only writer of `medtech/alarms/ack`.** A message there is a request. Edge accepts or rejects it.
3. **The cloud records events and raises nothing.** Losing the cloud must not change a bedside alarm.
4. **State is a full snapshot, retained and repeated as a heartbeat.** A UI that connects late or misses a message is correct after the next snapshot.
5. **Events are separate from state.** An alarm that ends disappears from the snapshot, so the audit record needs its own message with a gap-detecting sequence.
6. **`condition` is an open code, not an enum.** With an enum, a consumer on an older pin would reject a snapshot that holds a new condition and drop every alarm in it.
7. **Limits, delays and priorities stay in edge configuration.** They are illustrative demo values and do not belong in a wire contract.

## Scope of claims

This is an educational project, not a medical device. The states and rules are described in this repo's own words. No text, table or figure from a paid standard is reproduced, and no conformity with one is claimed.

## Consequences

- The UI is no longer subscribe-only. It gains write access to one topic and needs a sign-in before it may publish.
- Broker ACLs and the cloud bridge need entries for the new topics.
- ADR 0003 strips unknown fields only at the top level. A field added inside an `alarms` item would make a consumer on an older pin reject the whole snapshot, so it is BREAKING until consumers also strip nested fields. The guard reports it as BREAKING (amended 2027-01-01: a change under `items` already was; a new optional field in any nested closed object now is too).
- Removing the cloud's alerts and acknowledge route is a breaking cloud API change and ships in that repo.

## Alternatives considered

- **Cloud as alarm authority:** a network failure would silence the bedside.
- **UI computes alarms:** a page reload would lose latched alarms, and two open pages could disagree.
- **One retained topic per alarm:** ended alarms need explicit deletion, and a consumer cannot tell a full set from a partial one.
- **Events only:** a late subscriber cannot rebuild the current alarms without a replay.
