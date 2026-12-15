# Two offline receiver pilots

Run in this directory with Python 3.10+ and no third-party packages:

```sh
python3 -B compare_pilots.py
(cd sqlite && python3 -B -m unittest -v)
(cd jsonl  && python3 -B -m unittest -v)
```

The SQLite pilot writes a transactional inbox and exports a separate receipt
table. In this fixture event timestamps are logical labels within a batch
transaction. A second implementation writes append-only station journals,
seals a logical horizon, and projects observations to separate files. Its
oracle independently reads the physical journals. This file-based experiment
has four constructed worlds and thirteen views; its replay impacts exported
rows, not physical effects. It is a cardinality study; unlike SQLite it does
not model payload versions or all delivery verdicts.

A matched control asks just one question: can the observer distinguish one
vs. two physical effects from its latest export? Both transports return the
same output within each opposite-outcome pair; their physical censuses return
one and two. The comparison intentionally aligns the property, not record
IDs or metadata. In JSONL the same ambiguity also occurs when a receiving
authority is omitted. Export coverage is stipulated and checked only in
these controlled fixtures, not inferred from latest records.

The implementations and tests are separate development evidence, not
independent production systems, cross-transport prevalence data, or the
planned 160-job holdout. Neither simulates wall-clock distributed guarantees.
