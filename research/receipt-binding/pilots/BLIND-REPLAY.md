# Same-version replay under masked receiver identities

Run these development controls from this directory:

```sh
python3 -B -m unittest -v test_blind_receipts
python3 -B compare_blind_replay.py | diff -u blind-replay.expected.json -
```

Each transport generates and qualifies its own native receipt observations.
One delivery plus the replay of its receipt and two independent deliveries
of the same version produce **identical observation bytes** after masking
effect identity. Receiver truth is one vs. two physical effects. Keeping
anonymous within-job identity equality separates the pair. This demonstrates
an observation limit for constructed samples, not a measured model score.

The projection retains only target membership and version class. Row
multiplicity stays visible; removing identities **after** deduplicating
would leak the answer. Raw namespaces, IDs, positions, times, retry flags,
and distinct counts are not emitted. The retained arm canonicalizes
qualified identity equality without using the names as ordering keys.

The driver is an openly labeled cross-check: both truth counts and projected
observations appear in its report. It is not a blinded scorer or proof of
storage/process isolation. A separate holdout gate must validate the actual
scorer inputs, command metadata and role separation; do not reuse these
controls as holdout cases.
