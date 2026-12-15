# Paired result accounting (development only)

A valid `unknown` is an experimental result: the adapter saw evidence and
could not decide. Missing output, timeout, invalid evidence and malformed or
duplicate results are failures, not agreement or abstention.

Run in this directory (Python 3.10+) without third-party packages:

```sh
python3 -B -m unittest -v test_paired_score
python3 -B run_paired_pilot.py | diff -u paired-dev-output.json -
```

Here the common property is **one physical effect in the covered universe as of
the transport's inclusive logical cutoff**. It does not require the right
payload version, which is not modeled by the JSONL pilot. Cutoffs, IDs,
names and payload bytes do not match literally across implementations; the
two semantic cases are one vs. two writes, all at or before each respective
cutoff. This is not a wall-clock snapshot, a cross-implementation equality
claim about observed bytes, or a statement about unexercised scopes.

Across the four case/view pairs both transports are decisive on two full
exports, and both are undecided on both latest-only exports. Thus raw
agreement is 4/4, but decisive coverage is only 2/4. Removing one
latest-only prediction leaves the denominator at four, reduces eligible
agreement pairs to three, and records one missing output (not a third
kind of agreement). The raw counts and the induced failure are stored side
by side. These are correlated development cases, not accuracy estimates.

## Input format

`python3 paired_score.py MANIFEST.json LEFT.json RIGHT.json`

Each input is a JSON array. Manifest rows use string keys `case`, `view`
and `property`. A successful prediction repeats the key and has
`"status":"ok","value":"yes|no|unknown"` (choose one literal). Failure
statuses are `timeout`, `invalid_evidence` and `error`, with no value.
Keys are predeclared: missing, duplicate and unscheduled keys are accounted
for without changing the denominator. Report includes the full paired
3×3 table, decisive coverage, and statuses for both transports. A zero
denominator yields JSON null for the relevant rate. CLI exits 1 for row
failures/extra rows and 2 for invalid file or manifest.

Agreement alone is not correctness; ground truth and its own eligibility
checks are separate. The pilot file reports physical counts separately.
This is not a frozen protocol and no independent test set was consumed.
