# Repository structure

Moved from the root README.

```
medtech-telemetry-contract/
├── schemas/
│   ├── vitals/
│   │   └── vitals.schema.json
│   └── predictions/
│       ├── predictions.schema.json
│       └── prediction-status.schema.json
├── examples/
│   ├── vitals/
│   │   └── vitals.example.json
│   └── predictions/
│       ├── predictions.example.json
│       └── prediction-status.example.json
├── docs/
│   ├── vitals.md
│   ├── predictions.md
│   └── contract-lifecycle.md
├── scripts/
│   ├── compatibility_guard.py
│   └── extract_release_notes.py
├── CHANGELOG.md
├── VERSION
└── .github/workflows/
        ├── validate.yml
        └── release.yml
```

