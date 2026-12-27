# ADR 0002: Shared Vitals Validity Ranges

- Status: Accepted, amended 2026-12-26 (contract 3.2.0, see Amendment)
- Date: 2026-12-19
- Deciders: Contract maintainers

## Context

The three vitals consumers do not agree on what a valid value is:

- `schemas/vitals/vitals.schema.json` sets minimums only (`>= 0` on most fields; `o2_sat` also has `maximum: 100`). `temperature` has no bounds.
- medtech-edge-analytics rejects the whole message when a value is outside `_VITAL_RANGES` (`src/mqtt/mqtt_payload.py`), for example `hr` 30-180, `bp_sys` 60-200.
- medtech-telemetry-cloud (`api/models/mqtt_payload.py`, `VitalPayload`) checks no range.

A heart rate above 180 bpm is real in sepsis, so edge can drop genuine readings, while cloud stores values no sensor could produce. The ranges must come from one place and mean one thing.

## Decision

### 1. What the range means

The range is a **plausibility limit**: it rejects only values that cannot be a real measurement (sensor fault, unit error, transport corruption). It is deliberately wider than any clinical alert threshold. Alarm thresholds are a separate concern (Phase 3, IEC 60601-1-8) and must not be encoded here.

Bounds are inclusive. `NaN` and `Infinity` are always out of range.

### 2. Limits

| Field | Unit | Min | Max | Current edge | Basis |
|---|---|---|---|---|---|
| `hr` | bpm | 0 | 300 | 30-180 | Ventricular rates reach ~300 bpm in atrial flutter with 1:1 conduction and in ventricular tachyarrhythmia [1]; complete heart block can run in the 20s [1]. 0: no heartbeat. Outer envelope in benchmark data cleaning is 0-350 [2]. |
| `bp_sys` | mmHg | 0 | 300 | 60-200 | Profound shock is reported with systolic pressure in the 30s-40s under invasive monitoring; hypertensive emergencies exceed 250 [3]. 0: no pulse. Outer envelope 0-375 [2]. |
| `bp_dia` | mmHg | 0 | 200 | 30-130 | Same sources as `bp_sys`; diastolic pressure collapses in vasodilatory shock [3]. 0: no pulse. Outer envelope 0-375 [2]. |
| `o2_sat` | % | 0 | 100 | 50-100 | Pulse oximeters are accuracy-validated for 70-100% only [4]; readings between 30 and 70 are real but imprecise, 0: no pulse. The schema already caps at 100. |
| `temperature` | C | 25 | 45 | 32-42 | Lowest documented survival from accidental hypothermia is 13.7 C [5], but a monitored inpatient sample below 25 C is not credible; heat illness above 45 C is incompatible with life [6]. Outer envelope 14.2-47 [2]. |
| `respiratory_rate` | breaths/min | 0 | 80 | 5-60 | Adult tachypnea in severe distress reaches the 60s; agonal breathing is 2-4 [7]. 0: no breath. Outer envelope 0-330 [2]. |
| `wbc` | 10^3/uL | 0.1 | 500 | 0.5-100 | Hyperleukocytosis in leukaemia commonly exceeds 100 and is reported above 400 [8]; agranulocytosis falls below 0.5. |
| `lactate` | mmol/L | 0.1 | 30 | 0.1-30 | Severe lactic acidosis is reported into the 20s [9]; sepsis guidance acts at 2 and above [10], far below this limit. Unchanged from edge. |
| `creatinine` | mg/dL | 0.1 | 30 | 0.1-30 | Dialysis-dependent kidney failure reaches the 20s; AKI staging is defined at multiples of baseline [11]. Unchanged from edge. |
| `sirs_score` | points | 0 | 4 | 0-4 | Definitional [12]. Already enforced by the schema. |
| `qsofa_score` | points | 0 | 3 | 0-3 | Definitional [13]. Already enforced by the schema. |

Cross-field check (advisory, not a range): `bp_dia` should not exceed `bp_sys`. Consumers may log it but must not reject on it until a later ADR decides otherwise.

### 3. Consumer behaviour for an out-of-range value

Recommended: **reject the whole message, never clamp or coerce.**

- Edge: drop the message from the inference buffer, publish nothing for it, and report the rejection on `medtech/predictions/status`. This matches the existing rule that degraded results are suppressed and reported, and that no placeholder risk score is published.
- Cloud: reject the ingest, do not write to Postgres or InfluxDB, log the field and value, and increment a rejection counter.
- UI: ignore the payload and keep showing the last valid state until `DATA_STALE_TIMEOUT_MS` expires.

Rationale: by construction the limits exclude values that cannot be real, so an out-of-range value is evidence of a faulty producer, and a mixed payload with one bad field is not trustworthy for the others. Accept-and-flag was considered; it needs a new `quality` vocabulary and every consumer would still have to decide what to do with a flagged value, so it adds a contract surface without removing the rejection decision.

### 4. Rollout

- This ADR changes no schema file. The matching `minimum`/`maximum` keywords ship with the next contract release in Phase 3, as a MINOR or BREAKING change decided against the compatibility guard at that time.
- Until then edge and cloud enforce the limits in code, with boundary tests at each limit. Producers (vitals-publisher) already validate against the vendored schema and must keep generating values inside these limits.
- The table in this ADR is the single source of truth until the schema carries the bounds.

## Amendment 2026-12-26: a stopped heart is a measurement

The first version set the lower limits for a living patient: `hr` 20, `bp_sys` 30, `bp_dia` 10, `o2_sat` 30, `respiratory_rate` 2. A patient in cardiac arrest is outside all of them, so every consumer rejected the message. In a simulation staff saw `VITALS_STALE` (MEDIUM) and then `VITALS_REJECTED` (LOW), and no HIGH alarm.

**Decision:** the lower limit of these five fields is 0. A 0 means that a working sensor finds no heartbeat, breath or pulse.

**Faulty sensors stay distinguishable:**

| Situation | Producer sends | Result |
|---|---|---|
| Heart, breathing or pulse stopped | 0 | Accepted. Edge raises HIGH patient alarms |
| Impossible reading | The value, for example -1 or 900 | Rejected. Technical alarm `VITALS_REJECTED` |
| Sensor disconnected | Nothing | Technical alarm `VITALS_STALE` |

**Options considered:**

| Option | Why not |
|---|---|
| Keep the limits, raise `VITALS_REJECTED` to HIGH | A loose cable and an arrest would look the same |
| Edge reads `hr` from a rejected message | The publisher, screen and cloud would still refuse it, and edge would act on data that breaks the contract |
| Add a cardiac arrest flag or a per-signal status | Clearer, but consumers on an older pin drop the unknown field and reject the 0 anyway |
| Allow `null` for "no reading" | Breaking for every consumer. The better long-term answer for a single disconnected sensor |

**Known limits:** a sample cannot say that one sensor is disconnected, so the whole sample is withheld. A producer that wrongly sends 0 for a loose sensor causes a false HIGH alarm. That is accepted, because a missed arrest is worse. Values between 0 and the old limits are accepted too.

## Consequences

- Edge stops dropping real tachycardia (hr 181-300) and severe hypotension/hypertension readings.
- Cloud gains protection against impossible values it currently stores.
- The limits are wide, so they will not catch a subtle sensor drift; that remains the job of signal-quality handling and alarm logic.
- Pediatric and neonatal ranges differ (for example normal `hr` and `respiratory_rate`). The platform is adult-synthetic only; widening for other populations needs a new ADR.

## References

1. Page RL et al. 2015 ACC/AHA/HRS Guideline for the Management of Adult Patients With Supraventricular Tachycardia. Circulation 2016;133:e506-e574. Also Kusumoto FM et al. 2018 ACC/AHA/HRS Guideline on Bradycardia and Cardiac Conduction Delay. Circulation 2019;140:e382-e482.
2. Harutyunyan H et al. Multitask learning and benchmarking with clinical time series data. Scientific Data 2019;6:96 (valid-range table for MIMIC-III variables).
3. Evans L et al. Surviving Sepsis Campaign: International Guidelines 2021. Crit Care Med 2021;49:e1063-e1143; Whelton PK et al. 2017 ACC/AHA Hypertension Guideline. Hypertension 2018;71:e13-e115.
4. ISO 80601-2-61:2017 Particular requirements for basic safety and essential performance of pulse oximeter equipment; FDA, Pulse Oximeters - Premarket Notification Submissions [510(k)s] guidance.
5. Gilbert M et al. Resuscitation from accidental hypothermia of 13.7 C with circulatory arrest. Lancet 2000;355:375-376.
6. Bouchama A, Knochel JP. Heat stroke. N Engl J Med 2002;346:1978-1988.
7. Cretikos MA et al. Respiratory rate: the neglected vital sign. Med J Aust 2008;188:657-659.
8. Porcu P et al. Hyperleukocytic leukemias and leukostasis. Leuk Lymphoma 2000;39:1-18.
9. Kraut JA, Madias NE. Lactic acidosis. N Engl J Med 2014;371:2309-2319.
10. Evans L et al., Surviving Sepsis Campaign 2021 (see 3).
11. KDIGO Clinical Practice Guideline for Acute Kidney Injury. Kidney Int Suppl 2012;2:1-138.
12. Bone RC et al. ACCP/SCCM Consensus Conference definitions for sepsis and organ failure. Chest 1992;101:1644-1655.
13. Singer M et al. The Third International Consensus Definitions for Sepsis and Septic Shock (Sepsis-3). JAMA 2016;315:801-810.
