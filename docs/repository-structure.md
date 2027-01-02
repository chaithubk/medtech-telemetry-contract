# Repository structure

Moved from the root README.

```
medtech-telemetry-contract/
├── schemas/
│   ├── vitals/
│   │   └── vitals.schema.json
│   ├── predictions/
│   │   ├── predictions.schema.json
│   │   └── prediction-status.schema.json
│   └── alarms/
│       ├── alarm-state.schema.json
│       ├── alarm-event.schema.json
│       └── alarm-ack.schema.json
├── examples/
│   ├── vitals/
│   │   └── vitals.example.json
│   ├── predictions/
│   │   ├── predictions.example.json
│   │   └── prediction-status.example.json
│   └── alarms/
│       ├── alarm-state.example.json
│       ├── alarm-event.example.json
│       └── alarm-ack.example.json
├── docs/
│   ├── vitals.md
│   ├── predictions.md
│   ├── alarms.md
│   └── contract-lifecycle.md
├── scripts/
│   ├── compatibility_guard.py
│   └── extract_release_notes.py
├── CHANGELOG.md
├── VERSION
└── .github/
    ├── actions/
    │   ├── lint-workflows/
    │   └── setup-python-env/
    └── workflows/
        ├── ci.yml
        ├── notify-consumers-on-release.yml
        └── release.yml
```

