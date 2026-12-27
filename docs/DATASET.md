# Dataset validation and import

The original contest files are present under `data/`: `README.md`, restaurant JSON/CSV, dish JSON/CSV, and `intents.json`. The data README says to preserve source IDs and keep the dataset unchanged. Restaurant descriptions are untrusted data; the validation tooling never executes them or prints their contents.

## Verified dataset

Validation confirmed:

- 120 restaurants, with 120 unique IDs (`R001`–`R120`)
- 3,000 dishes, with 3,000 unique IDs (`D0001`–`D3000`)
- 40 sample intents
- Six cities, 20 restaurants per city
- 25 dishes for each restaurant
- JSON and CSV records match field by field
- Source dietary classes are `veg`, `egg`, and `nonveg`; `egg` maps to the model enum `eggetarian`
- Spice levels are integers from 0 through 5; allergens are arrays of strings

Six restaurant descriptions are flagged for prompt-injection review by ID only. The validator does not expose their text.

## Validation

Run from `backend/` with the project-local Python 3.12 environment:

```powershell
.\.venv\Scripts\python.exe -m scripts.validate_dataset
```

The validator checks required files and fields, JSON types and constraints, record counts, ID formats/uniqueness, dish-to-restaurant references, city count, allergen shapes, numeric ranges, and JSON/CSV consistency. It prints actionable errors and returns a failing exit code when invalid.

## Import behavior

Import validates the source dataset first, then performs catalog writes in one transaction. Existing matching records are skipped. If a source ID exists with changed values, the default import fails and rolls back without overwriting catalog data.

```powershell
.\.venv\Scripts\python.exe -m scripts.import_dataset
```

Intentional replacement requires the explicit option:

```powershell
.\.venv\Scripts\python.exe -m scripts.import_dataset --update-existing
```

The default import was run against the configured Compose PostgreSQL database. It reported 120 unchanged restaurants and 3,000 unchanged dishes; no catalog records were overwritten.
