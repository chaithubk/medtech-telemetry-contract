# Consumer helpers

`python/contract_compat.py` implements the payload version rule from
`docs/adr/0003-consumer-version-compatibility.md`. `vectors/version-compat.json` is
the shared spec; every consumer runs it in its own tests, and a non-Python consumer
implements the rule from it.

Consumers copy both files unchanged. Fix bugs here, then re-copy. Once a contract
release includes `helpers/`, the consumers' vendor workflows can fetch them by tag.
