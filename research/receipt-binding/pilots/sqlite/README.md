# Development pilot: a SQLite receiver that can disagree with its latest receipt

From this directory, run:

```sh
python3 -B -m unittest -v
python3 -B sqlite_receiver.py | diff -u dev-output.json -
```

The fixture writes a separate SQLite database for each of ten constructed cases
and opens it read-only after commit. A physical inbox query gives committed
effect truth. A separate receipt-table query provides the observer's input.
The two share a deterministic fixture and are **not separate transports**.

In four cases the same latest receipt can hide one effect, one effect plus a
replayed log row, or two distinct effects (same version or superseded version).
Controls cover a wrong/latest version, missing coverage, and a second
authority writing just before, on, or after the inclusive cut. Seven tests
check the result, rollback, identity, export mutation, and that removing
effect IDs before deduplicating avoids leaking the label.

Coverage is known from the fixture's deliberately closed construction, not
proved by the classifier. Do not assume arbitrary SQL exports are complete;
there is no external coverage certification here. This is development-only
material, not frozen benchmark data, production evidence, or 160 held-out jobs.
