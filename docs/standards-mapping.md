# Standards Mapping (informative)

This note relates the vitals contract fields to public standards. It is informative only. It does not change the
schema, and the contract is not a conformant FHIR profile. Codes are indicative: confirm each against the current
LOINC release before relying on it.

## Vitals fields to FHIR Observation / LOINC

Target resource: [HL7 FHIR Observation](https://hl7.org/fhir/observation.html). For the vital signs, see the
[FHIR Vital Signs profile](https://hl7.org/fhir/R4/vitalsigns.html).

| Contract field | Unit in contract | LOINC (indicative) | Notes |
|---|---|---|---|
| `hr` | bpm | 8867-4 Heart rate | |
| `bp_sys` | mmHg | 8480-6 Systolic blood pressure | Component of panel 85354-9 |
| `bp_dia` | mmHg | 8462-4 Diastolic blood pressure | Component of panel 85354-9 |
| `o2_sat` | % | 2708-6 Oxygen saturation in arterial blood | 59408-5 for pulse oximetry |
| `temperature` | degC | 8310-5 Body temperature | |
| `respiratory_rate` | breaths/min | 9279-1 Respiratory rate | |
| `wbc` | 10^3/uL | 6690-2 Leukocytes [#/volume] in blood | |
| `lactate` | mmol/L | 2524-7 Lactate in serum or plasma | |
| `creatinine` | mg/dL | 2160-0 Creatinine in serum or plasma | |
| `altered_mentation` | boolean | Derived from 9269-2 Glasgow coma score total | True when GCS < 15 |
| `sirs_score`, `qsofa_score` | integer | Derived scores, no direct code | Computed from the other fields |
| `timestamp` | ms epoch | `Observation.effectiveDateTime` | FHIR uses ISO 8601 |
| `patient_id` | string | `Observation.subject` | Synthetic identifiers only |

## Clinical definitions

- Sepsis and qSOFA: Singer M, et al. *The Third International Consensus Definitions for Sepsis and Septic Shock
  (Sepsis-3)*. JAMA 2016;315(8):801-810. [doi:10.1001/jama.2016.0287](https://doi.org/10.1001/jama.2016.0287)
- SIRS: Bone RC, et al. ACCP/SCCM Consensus Conference. Chest 1992;101(6):1644-1655.
- Training and evaluation data used by consumers: [PhysioNet/CinC Challenge 2019](https://physionet.org/content/challenge-2019/1.0.0/),
  and [Synthea](https://synthetichealth.github.io/synthea/) synthetic patients.

## Transport

MQTT topics follow the [MQTT 3.1.1 / 5.0](https://mqtt.org/mqtt-specification/) specification. Topic names are
project-specific and carry no standard meaning.
