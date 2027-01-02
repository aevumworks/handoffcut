# Project an eligible task queue from a pinned graph snapshot

Combine the existing local
[task graph store](task_graph_store.py) with the
[exact weighted priority algorithm](TASK-PRIORITY-RECEIPT.md).
The new read-only projection does **not** assign or execute
tasks. It tells a scheduler or operator which tasks are eligible
using one consistent, explicitly approved snapshot.

- Ready: status is open and every dependency is closed.
- Blocked, already running, closed, or dependency-waiting tasks
  are held, regardless of their size or estimated cost.
- The score is the total remaining declared cost of the task
  and its distinct unfinished descendants, once each. Closed
  tasks contribute zero. Blocked or running descendants can
  contribute remaining cost but are not made eligible.
- Ties use task ID order, not mutable labels.

Supply the identity/revision/hash token from
`python -S -B task_graph_store.py read graph.sqlite`, plus a
complete mapping of task ID to nonnegative estimated cost:

```json
{"expected":{"store_id":"...","revision":0,"sha256":"..."},
 "costs":{"collect":3,"review-a":5,"review-b":4,"deliver":8}}
```

```sh
python -S -B task_ready_plan.py graph.sqlite request.json
```

It reads the database in SQLite read-only mode. Exit 0 returns
the snapshot plan; exit 1 means the token is stale and **no
ready list is returned**, and exit 2 means unavailable. No
automatic retry, write, scheduler dispatch or future watch.
The token identifies the snapshot used; the plan is not an
authorization to act after another revision.

```sh
python -S -B task_ready_plan_native.py
python -S -B -m unittest test_task_ready_plan
```

[Five-stage native SQLite replay](task-ready-plan-observed.json):
the expensive blocked/running tasks never enter the ready set;
a shared delivery is counted once, the ready order changes as
dependencies close, and four stale requests expose no ready
list. Actual CLI and in-process results agree; database SHA-256
is unchanged during each read. A separate independent traversal
matches ready sets/scores across 128 invented graphs.

## Verify the delivered plan independently

An optimized producer's output should not be accepted merely because
it reports the expected snapshot token or number of ready tasks.
The independent `task_ready_acceptance.py` checker takes the complete
approved snapshot from `task_graph_store.py read` and the approved
cost mapping:

```json
{"snapshot":{"store_id":"...","revision":0,"sha256":"...","graph":[...]},
 "costs":{"collect":3,"review-a":5,"review-b":4,"deliver":8}}
```

Provide this file's independently established SHA-256, and the actual
JSON emitted by the projection command:

```sh
python -S -B task_ready_acceptance.py approved.json delivered.json --require-approved-sha256 APPROVED_HASH
```

It recomputes eligibility and unique-descendant costs using a separate
ordinary set/BFS traversal, not the optimized bit-plane implementation.
It verifies exact output fields/types, priorities, unfinished impact,
ordering, all held tasks and waiting dependencies, counts and snapshot
identity. Wrong fields return exit 1 with differing categories; invalid
or unavailable evidence exits 2. Neither the graph store nor files
are modified. This validates a historical pinned snapshot, **not**
current freshness, cost-estimate accuracy, or authorization to dispatch
after another writer changes the store.

```sh
python -S -B task_ready_acceptance_native.py
python -S -B -m unittest test_task_ready_acceptance
```

33 actual CLI comparisons across five real temporary SQLite revisions
accept all five native producer plans and reject 28 deliberately modified
controls: old revision, wrong priority, wrong impact, omitted held task,
blocked task promoted, or wrong ordering. A separate 128 seeded task
graphs compare full producer results and the independent acceptance
route; revision-altered variants are rejected. The shared diamond
descendant is counted exactly once. All source files are unchanged
during review. No task is executed.

### Try the exact producer and verifier in one ZIP

[Download the standalone trial](examples/task-ready-trial/task-ready-trial.zip),
extract it, and run `python -S -B task_ready_trial.py` using Python 3.10+.
No package installation, service, or task execution. It creates only
disposable temporary SQLite/JSON files and prints the 5 accepted /
28 rejected comparisons. ZIP SHA-256:

`54d8f8005590391594ea0e9d8af541cb9a02898cceb96a917cbfe0eb41b0d739`
