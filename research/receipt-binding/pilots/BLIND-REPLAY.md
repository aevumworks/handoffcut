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

## Scorer input probe (development only)

```sh
python3 -B score_blind_replay.py
python3 -B -m unittest -v test_scorer_ingress
```

The driver reuses the **qualified full-history** SQLite and JSONL pairs
above. This is a precondition, not something the scorer can infer from its
input. **Never pass a partial, latest-only or unqualified export**: even an
empty list would be interpreted as verified absence.

For each observation it starts a fresh Python process with a fixed command,
empty supplied environment, closed nonstandard descriptors and one staged
script. The only varying input supplied to that process is a single compact
JSON array on stdin, without a trailing newline. Rows contain only the role
and version class, plus anonymous equality indices in the retained arm.
Re-projecting and checking byte equality rejects alternate orderings,
metadata, number spellings and arbitrary alias choices. Invalid input is
an error, not an abstention. The driver checks the SHA-256 returned with
each verdict against the actual bytes it submitted.

Order: SQLite replay, SQLite duplicate, JSONL replay, JSONL duplicate.
Physical counts are 1, 2, 1, 2. All four masked answers are unknown;
with equality the answers are yes, no, yes, no. Reversing all eight calls
and restoring the result order must give the same answers. The second pass
is a control, **not** eight more jobs.

This tests an input interface, **not OS isolation**. The parent knows the
answers, the scorer is trusted code on the same host, and the digest is
not a sealed prediction or an attestation. No role separation, hidden
holdout, side-channel resistance or production performance is implied.
