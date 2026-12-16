# An empty receiver history does not prove intentional silence

Run `python3 -B -m unittest -v test_checked_silence` from this directory.

The closed SQLite fixture has one pre-bound delivery obligation. Its effect
inbox and controller decision ledger are different evidence lanes. Both are
read within one SQLite transaction. The effect view is qualified against
the physical inbox; the test operator separately attests coverage of the
controller ledger. The silence verdict never infers permission, intent, or
completeness from an empty export.

| Eligible decision at inclusive cutoff | Effect view | Interpretation |
| --- | --- | --- |
| No terminal decision or only queued | Complete, empty | Not intentional silence |
| Terminal send | Complete, empty | Not intentional silence |
| Authorized terminal suppression | Complete, empty, decision history complete | Intentional silence |
| Authorized terminal suppression | Incomplete effect or decision coverage | Unknown |
| Authorized terminal suppression | At least one physical effect by cutoff | Not intentional silence |
| Late, foreign, or disallowed suppression | Complete, empty | Not intentional silence |
| Two conflicting terminal records | Any | Invalid evidence |

A missing terminal decision is unknown if the decision ledger is incomplete.
A retry of the same decision record is not a second terminal decision. Later
effects are not backdated into the cutoff; a presence check is not itself a
recommendation to send, retry, cancel or suppress anything.

This is a synthetic one-operation, logical-cutoff control. A decision
authority is fixed by the operator, not authenticated by the program; no
physical-time or production guarantees. The JSONL pilot does not yet have
this decision lane. None of these cases belong to an independent holdout.
