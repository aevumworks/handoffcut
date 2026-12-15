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
Controls cover a wrong/latest version, missing coverage, and second-authority
event ticks before, on, or after the inclusive logical cut. The fixture commits
those rows in one transaction; this is not a real-time commit-boundary test.
Tests also cover replays of an older receipt at the same tick: the original
inbox order, not export replay position, determines which effect is latest.
Other checks cover rollback, identity, export mutation, and masking ID before
deduplication to avoid leaking the answer.

Coverage is known from the fixture's deliberately closed construction, not
proved by the classifier. Do not assume arbitrary SQL exports are complete;
there is no external coverage certification here. This is development-only
material, not frozen benchmark data, production evidence, or 160 held-out jobs.
