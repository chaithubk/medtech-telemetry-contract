"""Alarm payload rules that the schemas must enforce (docs/alarms.md)."""

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[1]


def load(kind, name):
    return json.loads((ROOT / kind / "alarms" / name).read_text(encoding="utf-8"))


NAMES = ("alarm-state", "alarm-event", "alarm-ack")
SCHEMAS = {n: load("schemas", f"{n}.schema.json") for n in NAMES}
EXAMPLES = {n: load("examples", f"{n}.example.json") for n in NAMES}

CLEARED = {"state": "LATCHED_UNACKED", "ack": None, "cleared_at_ms": 1766600050000}
UNACKED = {"state": "ACTIVE_UNACKED", "ack": None}
RAISED = {"event": "RAISED", "ack_id": None, "actor_id": None}
REJECTED = {"event": "ACK_REJECTED", "reason": "UNKNOWN_ALARM", "condition": None, "priority": None}


def is_valid(name, payload):
    return Draft7Validator(SCHEMAS[name]).is_valid(payload)


def state_with(**changes):
    payload = copy.deepcopy(EXAMPLES["alarm-state"])
    payload["alarms"][0].update(changes)
    return payload


def without(payload, key):
    return {k: v for k, v in payload.items() if k != key}


@pytest.mark.parametrize("name", NAMES)
def test_schema_is_draft7_and_accepts_its_example(name):
    Draft7Validator.check_schema(SCHEMAS[name])
    assert is_valid(name, EXAMPLES[name])


@pytest.mark.parametrize("name", NAMES)
def test_every_required_field_is_enforced(name):
    for key in SCHEMAS[name]["required"]:
        assert not is_valid(name, without(EXAMPLES[name], key)), key


@pytest.mark.parametrize("name", NAMES)
def test_unknown_top_level_field_is_rejected(name):
    assert not is_valid(name, {**EXAMPLES[name], "patient_name": "x"})


def test_empty_snapshot_is_valid():
    assert is_valid("alarm-state", {**EXAMPLES["alarm-state"], "alarms": []})


@pytest.mark.parametrize(
    "changes",
    [
        UNACKED,
        CLEARED,
        {**UNACKED, "kind": "technical", "condition": "VITALS_STALE", "patient_id": None},
        {"condition": "CONDITION_ADDED_LATER"},
    ],
    ids=["unacked", "latched", "technical-without-patient", "unknown-condition"],
)
def test_valid_alarm(changes):
    assert is_valid("alarm-state", state_with(**changes))


@pytest.mark.parametrize(
    "changes",
    [
        {"ack": None},
        {"state": "ACTIVE_UNACKED"},
        {**CLEARED, "cleared_at_ms": None},
        {**UNACKED, "cleared_at_ms": 1766600050000},
        {**CLEARED, "kind": "technical"},
        {"patient_id": None},
        {"priority": "URGENT"},
        {"state": "CLEARED"},
        {"condition": "lower case"},
        {"extra": 1},
    ],
    ids=[
        "acked-without-ack",
        "unacked-with-ack",
        "latched-without-clear-time",
        "active-with-clear-time",
        "technical-latched",
        "patient-alarm-without-patient",
        "unknown-priority",
        "unknown-state",
        "malformed-condition",
        "extra-field",
    ],
)
def test_invalid_alarm(changes):
    assert not is_valid("alarm-state", state_with(**changes))


@pytest.mark.parametrize("changes", [RAISED, REJECTED], ids=["raised", "rejected"])
def test_valid_event(changes):
    assert is_valid("alarm-event", {**EXAMPLES["alarm-event"], **changes})


@pytest.mark.parametrize(
    "changes",
    [
        {"actor_id": None},
        {**RAISED, "actor_id": "user-01"},
        {**REJECTED, "reason": None},
        {"reason": "EXPIRED"},
        {**RAISED, "priority": None},
        {"event": "SILENCED"},
    ],
    ids=[
        "ack-without-actor",
        "raise-with-actor",
        "rejection-without-reason",
        "reason-without-rejection",
        "raise-without-priority",
        "unknown-event",
    ],
)
def test_invalid_event(changes):
    assert not is_valid("alarm-event", {**EXAMPLES["alarm-event"], **changes})
