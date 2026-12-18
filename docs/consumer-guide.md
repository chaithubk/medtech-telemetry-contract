# Using the contract from another repo

Moved from the root README.

Consumers should pin to a release tag (or commit SHA) and copy or reference the canonical schema path.

```bash
git submodule add https://github.com/chaithubk/medtech-telemetry-contract contracts/telemetry
cd contracts/telemetry && git checkout v2.1.0
```

Then use:

- `schemas/vitals/vitals.schema.json`

Python:

```python
import json
import jsonschema

with open("contracts/telemetry/schemas/vitals/vitals.schema.json", "r", encoding="utf-8") as f:
    schema = json.load(f)


def validate_vitals(payload: dict) -> None:
    jsonschema.validate(instance=payload, schema=schema)
```

JavaScript / TypeScript:

```js
import Ajv from "ajv";
import schema from "./contracts/telemetry/schemas/vitals/vitals.schema.json";

const validate = new Ajv().compile(schema);

export function validateVitals(payload) {
    if (!validate(payload)) {
        throw new Error(JSON.stringify(validate.errors));
    }
}
```


## Comparing versions

```bash
git fetch --tags
git diff v2.0.0..v2.1.0 -- schemas/vitals/vitals.schema.json
```
