# Completeness from another snapshot is not evidence

In a closed append-only receiver, the rows and coverage watermark must
describe the same snapshot. A perfectly fresh watermark cannot vouch
for rows retained from an earlier transaction.

```sh
python examples/receiver-watermark-snapshot.py
node --test test/receiver-watermark-snapshot.test.mjs
```

The fixture uses real SQLite WAL with three connections. The writer
commits the second matching effect and advances a contiguous settlement
watermark in one transaction. The old reader has already pinned its
snapshot at sequence 1. The fresh reader sees sequence 2. The requested
cutoff is explicit, not inferred from the received rows. Actual
receipt-summary exactly-once classifications (at-least-once is yes
throughout):

| Case | Old/new watermark | Mixed old rows / fresh watermark | Same old snapshot | Fresh snapshot |
| --- | --- | --- | --- | --- |
| Commit; request cutoff 2 | 1/2 | yes (wrong) | unknown | no |
| Commit; request cutoff 1 | 1/2 | yes | yes | yes |
| Rollback; request cutoff 2 | 1/1 | unknown | unknown | unknown |
| Rollback; request cutoff 1 | 1/1 | yes | yes | yes |
| No change; request cutoff 1 | 1/1 | yes | yes | yes |

The old rows are entirely adequate for the older requested cutoff on
this append-only fixture. When the cutoff is beyond their associated
watermark, `complete:false` preserves uncertainty; importing the
fresh watermark from another snapshot falsely upgrades the export.
The fresh snapshot catches both settled effects for cutoff 2.
The test actually invokes the existing receipt CLI on all 15 exports.

The demonstration assumes a trusted contiguous completeness watermark
updated atomically with append-only effects, an independently specified
logical cutoff, and no deletion or restore. It is not a scheme to
derive completeness from maximum row IDs, a production exactly-once
guarantee, a remote receiver audit, or retry authorization. All data
are fictional, temporary SQLite files; no external effects are sent.
See also [the earlier snapshot replay](receiver-read-snapshot.py) and
[SQLite isolation](https://sqlite.org/isolation.html).
