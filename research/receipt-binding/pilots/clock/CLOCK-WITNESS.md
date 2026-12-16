# Local monotonic visibility witness

Run `python3 -B -m unittest -v` for deterministic interval tests, or
`python3 -B clock_witness.py --seconds 30` for a timed development run.
Timing and observed ns will change across runs; scheduled cases are not
repeated until they produce the desired outcomes.

Each of eight offline jobs writes a single immutable effect into either
a SQLite database or a file made visible by same-filesystem atomic rename.
The observer uses separate native reads and samples a local monotonic
clock immediately before and after each read. There is no shared cloud
message, distributed clock, or dependence on wall time. A closed conservative
interval from the start of the last absent read to the end of the first
present read encloses the first independently observed change, assuming
fresh monotone visibility of the immutable effect. The upper endpoint
at or before the inclusive cutoff is enough for “visible by”; a lower
endpoint strictly later is enough for “visible after.” An interval that
covers the cutoff stays unresolved. No positive read is “unobserved,”
not proof of permanent non-delivery. None of these observations reports
the instant of visibility at nanosecond precision.

The writer audit separately brackets the call to SQLite commit or atomic
rename. It is not supplied to the interval scorer. Sparse early and sparse
late controls therefore both remain unresolved in the observer-only view,
even if the separate writer calls are definitely on different sides of the
cutoff. Storage or read errors fail the run rather than fabricating an
absence sample. The stored output is one development run. The harness
does not establish power-loss durability, distributed cutoffs, or external
delivery. The atomic-file demonstration is not the existing JSONL
receiver's final production adapter, and no held-out data is collected.

For an external example of the same evidence boundary, see the pinned
[Kubernetes CronJob source walkthrough](CRONJOB.md), not a live cluster run.
