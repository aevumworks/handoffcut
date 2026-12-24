# A complete-looking export can join two different states

This closed replay investigates snapshot membership, not remote delivery or retry behavior. It complements the static [pagination crash fixture](../examples/pagination-crash.py). In a fictional mutable list, start with six rows (IDs 1–6), read the first two, then commit one deletion and one insertion of ID 7 using a separate SQLite writer. The total count stays six.

```sh
python examples/snapshot-export.py
```

Actual SQLite 3.55.0 replay (WAL mode):

| Mutation after first page | OFFSET | Keyset | Keyset ≤ initial max ID | One read transaction |
| --- | --- | --- | --- | --- |
| No mutation | 123456 | 123456 | 123456 | 123456 |
| Delete ID 1 (already seen) | 124567 | 1234567 | 123456 | 123456 |
| Delete ID 3 (not yet seen) | 124567 | 124567 | 12456 | 123456 |

The initial snapshot is always 123456. When deleting ID 1 the new state is 234567; six rows from OFFSET look complete by count, but match neither state. An initial high-water mark only constrains the upper bound, not membership: deleting unseen ID 3 still loses it. A single read transaction matches the initial state on all three closed cases. SQLite's documented [snapshot isolation in WAL mode](https://sqlite.org/isolation.html) explains the result.

This is a concrete control for export coverage. It does not prove that receiver records are immutable or complete, that another database has the same isolation semantics, or that a read snapshot covers external effects. The report never connects to any external store, sends anything, commits a real user operation, or recommends retrying. It demonstrates established transaction behavior, not a new protocol.
