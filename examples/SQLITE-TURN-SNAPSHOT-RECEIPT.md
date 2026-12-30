# The main SQLite file can remain byte-identical while turns are committed

In a local synthetic WAL-mode SQLite turn export, we checkpointed the
first turn then committed a second while keeping the writer open. The
original main file hash remained unchanged. A raw copy of that main file
passed SQLite quick_check but contained only the first turn. A separate
actual SQLite backup from the connection contained both turns and also
passed quick_check. Neither result needs a live service or an agent
sandbox. This is expected SQLite WAL behavior, not an upstream defect.

Do not treat an unchanged database file hash or structural integrity check
as proof of complete recent history. [SQLite WAL](https://sqlite.org/wal.html)
and [the online backup API](https://sqlite.org/backup.html) explain these
distinct storage semantics.

## Verify an already-exported standalone turn snapshot

The receiving checker supports a small illustrative data export with
one ordinary table `turns(id INTEGER PRIMARY KEY, body TEXT NOT NULL)`.
Independently retain the exact approved row IDs and SHA-256 of their text
bodies (UTF-8), for example:

```json
[{"id":1,"body_sha256":"APPROVED_UTF8_BODY_DIGEST"}]
```

```sh
python -S -B sqlite_turn_snapshot_receipt.py approved.json snapshot.sqlite --require-plan-sha256 APPROVED_PLAN_DIGEST
```

The receipt accepts only a settled standalone file with no companion
WAL, SHM or rollback journal, snapshots the bytes into a private temporary
copy and reads that copy without changing the input. It runs quick_check
and a fixed query, then compares exact expected IDs and payload hashes,
not just row counts. Missing, extra and changed IDs are reported without
revealing text. A same-count changed text control fails. Exit 0 = selected
rows match; 1 = different rows; 2 = unavailable/unsupported snapshot or
wrong approval digest. This is not a generic database migration,
live-database backup utility, or proof that an application can resume.
Do not point it at a live database. A standalone stale copy without its
sidecars cannot be identified from file format alone; the independent
approved roster is necessary.

Scope: trusted local export, 32 MiB snapshot, 4,096 selected turns,
bounded text, fixed table. No source files are modified; no arbitrary
SQL or model calls. To reproduce the actual local copy/backup and
recorded acceptance controls:

```sh
python -O -S -B -m unittest test_sqlite_turn_snapshot_receipt -v
```

For a six-case CLI trial from a fresh checkout (no installation):

```sh
python -S -B examples/try-sqlite-turn-snapshot.py
```

[Recorded verdicts](try-sqlite-turn-snapshot-observed.json).
