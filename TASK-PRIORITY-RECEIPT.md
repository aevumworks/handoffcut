# Exact weighted task-DAG priorities using bit-plane population counts

[Cargo #18023](https://github.com/rust-lang/cargo/issues/18023)
motivates this independent algorithm. It proposes bitset
reachability for reverse dependency priorities. The actual
[pinned Cargo source](https://github.com/rust-lang/cargo/blob/f4ff71ccbdaaa1ab8c5f1c317ef29b2d4ce8a96b/src/util/dependency_queue.rs#L103-L146)
includes each node in its own reachable set and adds its cost
again. Our general task receipt makes that choice explicit
(`once` or `self_extra`); it does not change Cargo or schedule tasks.

A task's successor set is represented by one Python integer.
For each binary weight bit k, construct a mask of all nodes
whose costs have that bit. Then the exact total for a successor
mask M is sum((M & plane[k]).bit_count() * 2**k). Unlike
enumerating all reachable vertices, weighted accumulation is
bounded by the cost bit width (31 here), including unique
weights. The graph has no cycles; duplicate input edges are
deduplicated and task IDs, not repeated labels, determine identity.

Independent per-node graph traversal, bit enumeration and
bit-plane accumulation match all **20,724** individual priorities
in 28 deterministic synthetic DAG/policy cases, including
zero/large costs, reordered inputs and shared descendants.

Local Python 3.12.16 median of three weighted-summation runs
after warmup, with identical precomputed reachability masks:

| Tasks | Costs | Enumeration | Bit planes | Ratio |
|---:|---|---:|---:|---:|
| 512 | 0..511 | 11.24 ms | 1.24 ms | 9.1x |
| 512 | 30-bit | 12.54 ms | 3.71 ms | 3.4x |
| 1500 | 0..511 | 126.40 ms | 4.12 ms | 30.6x |
| 1500 | 30-bit | 157.84 ms | 12.48 ms | 12.6x |
| 3000 | 0..511 | 845.21 ms | 12.60 ms | 67.1x |
| 3000 | 30-bit | 818.56 ms | 33.10 ms | 24.7x |

These figures are only weighted projection, including plane
construction, not end-to-end DAG or Cargo build speedup.
For sparse small sets the tradeoff may differ; no timing
threshold is asserted in CI.

```sh
python -S -B task_priority_receipt.py task-priority-example.json
python -S -B -m unittest test_task_priority_receipt
python -S -B task_priority_benchmark.py --timing
```

The example intentionally counts a shared descendant twice
and returns exit 1. The receipt accepts explicit task IDs,
nonnegative integer costs, dependencies, a self-weight policy
and optional observed roster; missing/extra/wrong IDs are
distinguished. Up to 4096 nodes and 65,536 input edges.
No external dependencies, real task scheduling, cache writes
or production compiler modifications.
[Exact replay digests](task-priority-observed.json).
