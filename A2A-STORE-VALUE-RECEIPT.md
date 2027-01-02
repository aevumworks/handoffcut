# Check that a persisted agent task keeps JSON value types

A successful save is not evidence of a correct fresh read. In the official
a2a-sdk 1.4.1 with SQLAlchemy 2.0.48 and an in-memory SQLite database, 32
synthetic task updates exercised eight scalar transitions in each of task
metadata, artifact data, message history and status message data. The
DatabaseTaskStore retained the previous value for 16 bool/number transitions;
InMemoryTaskStore preserved all 32 intended values. No external agent,
service, credentials or production data was used.

Python equality alone cannot distinguish true from 1, or false from 0.
The independent receipt compares JSON kinds recursively, treats integer
and floating-point representations of equivalent JSON numbers as equal,
and distinguishes missing/null, order and nested types. It takes the
SHA-256 of an independently approved intended JSON document, then compares
the complete freshly read JSON document. It is an acceptance check, not a
database patch, concurrency guarantee or recovery procedure.

```sh
python -m pip install 'a2a-sdk[sqlite]==1.4.1' 'sqlalchemy==2.0.48'
python a2a_store_native.py > /tmp/a2a-observed.json
python -m unittest test_a2a_value_receipt
python a2a_value_receipt.py approved.json freshly-read.json --sha256 <approved-sha256>
```

See [the actual native observations](a2a-store-observed.json).
