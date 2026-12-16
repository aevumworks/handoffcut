# Versioned JSONL receipt fixture

Run these commands here with Python 3.10+ (standard library only):

```sh
python3 -B demo.py
python3 -B -m unittest -v
```

The demo writes two independent station journals, seals the logical log
horizon, exports the complete view at tick 30, and compares the export
with a separate census of physical rows. It returns 4 rendered rows (two
physical effects, each replayed once), a digest of the validated exact
export bytes, and `bad_export_rejected: true` for a different export
with the same number of rows. A v1 effect at a second destination is
included; an extra v2 at tick 31 is excluded. The truthful exactly-once
target-v2 answer is false. Temporary files are cleaned by the demo.

This development fixture assumes intact, trusted, closed journals with one
writer. The expected cutoff and replay mode come from the fixture operator,
not the observer. The oracle reads the physical log without importing the
exporter. Complete qualification requires full history and both stations;
a latest-only or scoped export is not complete evidence. A missing station
is an evidence error rather than proof of absence. Hashes bind bytes, not
authorship or correctness of a real provider. Logical ticks do not establish
wall-clock commit time. These synthetic runs are not the official holdout.
