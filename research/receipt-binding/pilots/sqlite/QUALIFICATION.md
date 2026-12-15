# SQLite fixture qualification

Run `python3 -B -m unittest -v` in this directory. The development checker
reopens the closed physical SQLite inbox read-only, independently reconstructs
the requested logical cut, and compares the multiset (not just the count or
unique set) against the submitted observation. Scope, mode, cutoff, and
qualified IDs for replayed records are provided separately by the fixture
operator. Replay duplicates receipts, not physical rows. At equal logical
ticks the original inbox row sequence determines latest; replay position
cannot rewrite that ordering. Scope/compaction never qualifies as complete
history of both receiver authorities.

The negative controls include replacement of one effect with a duplicate
receipt so that the total row count stays the same, omitted or undeclared
replay, altered version, cutoff leakage, and malformed metadata. A missing
physical file fails qualification; it does not mean zero physical effects.

No database authenticity or physical wall-clock time is inferred. The
trusted physical path and a frozen, single-operation fixture are assumptions.
The checker compares one materialized observation; do not certify an
observation and then reread potentially changed rows for scoring. Keep this
development fixture and the oracle out of the blind test corpus and scorer.

## End-to-end checked classifier

`checked_decision.assess(path)` captures the actual observer rows, ignores
the raw helper's assumed coverage flag, verifies the rows against the separate
inbox query within the same SQLite read transaction, and classifies those
exact same rows. A coverage mismatch yields `invalid_evidence` with no
decision; missing storage yields `error`. This wrapper is for a trusted
development fixture, not a distributed or cryptographic proof.

The regression deletes one receipt from a physical inbox containing two
writes. The original raw helper alone produces a false “exactly once”; the
checked path rejects it and does not invoke the classifier. A WAL test adds
a write in between observation and verification to ensure that the two reads
remain on the same snapshot. `sqlite_receiver.observe` and `classify` are
still intentionally raw fixture functions for baseline comparisons.
