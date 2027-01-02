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
