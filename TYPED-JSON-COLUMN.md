# Opt-in type-aware JSON dirty checking

An agent can update a JSON flag from number 1 to boolean true and receive
a successful save with the previous number still persisted. The A2A
[store study](A2A-STORE-VALUE-RECEIPT.md) shows this on actual SDK calls.

For applications that own their SQLAlchemy models, an opt-in
`TypedJSON()` column implements the public `TypeDecorator.compare_values`
hook, reusing recursive JSON-kind equality. Existing JSON operators are
delegated to the underlying JSON implementation. No SDK internals or
existing schema are modified.

```python
from typed_json_column import TypedJSON
from sqlalchemy.orm import Mapped, mapped_column

# Inside your own mapped declarative class:
payload: Mapped[dict] = mapped_column(TypedJSON())
```

## Native SQLite results

SQLAlchemy 2.0.48 and 2.1.10, separate mapped tables with stock JSON and
the opt-in type, each executed 96 real transactions involving replacement
updates (assignment / Session.merge, flat / nested objects, 12 transitions).
Per version:

| Column | Incorrect fresh reads | Correct fresh reads | UPDATEs |
|---|---:|---:|---:|
| JSON | 16 | 32 | 20 |
| TypedJSON | 0 | 48 | 36 |

The 12 value-equivalent assignments in each strict column skipped UPDATE;
unrelated note remained unchanged and JSON string-index queries succeeded.

The two [older](typed-json-2048-observed.jsonl) and
[newer](typed-json-2110-observed.jsonl) captures are complete. This is a
replacement-assignment technique for valid ordinary JSON values, not
in-place mutable tracking, an A2A SDK patch, a schema migration, a
concurrency guarantee, or a promise for other databases. It does not
distinguish int/float representations of equal JSON numbers. Use freshly
read values and the independent receipt when delivery matters.

```sh
python -m pip install sqlalchemy==2.0.48
python typed_json_native.py
python -m unittest test_typed_json_evidence
```
