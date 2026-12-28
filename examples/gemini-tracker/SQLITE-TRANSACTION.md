# Local multiprocess graph-wide compare-and-commit

The [native Gemini tracker study](README.md) illustrates why serializing one agent's scheduler is insufficient. An alternative design for an independently owned local task store is a single SQLite transaction over the **whole graph**, with an explicit expected snapshot token. A per-task compare-and-swap cannot by itself protect cross-task cycles.

The dependency-free [task_graph_store.py](../../task_graph_store.py) is a separate prototype, **not a Gemini CLI patch or a modification of its files**. Each graph snapshot contains a store ID, monotonically increasing revision and exact canonical graph SHA-256. A writer provides that token and a full independently approved final graph. Inside `BEGIN IMMEDIATE`, the writer checks the current token, checks the fixed roster and the proposal's invariants, then updates version and body together. Stale tokens return a conflict receipt, not an invisible overwrite or automatic retry. A freshly approved combined proposal may be submitted against a freshly read token. A cyclic graph, missing dependency, closed task with open dependency, malformed graph or changed roster is refused.

## Run locally

Create `initial.json` containing a fictional task graph:

```json
[
  {"id":"A","status":"open","dependencies":[]},
  {"id":"B","status":"open","dependencies":[]}
]
```

```sh
python -S task_graph_store.py init task-example.sqlite initial.json
python -S task_graph_store.py read task-example.sqlite
```

The init command exclusively creates a new file; it never replaces an existing file. Build a separate request JSON with `expected` containing the exact returned `store_id`, `revision`, `sha256` and `proposed` containing the complete independently approved graph. Do not take current state from a tool's success output alone.

```sh
python -S task_graph_store.py commit task-example.sqlite proposal.json
```

Exit 0 = applied, 1 = stale (no mutation), 2 = invalid/unavailable. Read/init output the explicit graph; commit returns only the resulting token/status. A stale proposal must be re-evaluated, not blindly replayed. Any failed initialization may leave a new incomplete file; do not reuse an unverified store. Use only a trusted local store created by this implementation. It deliberately does not implement task addition/deletion, authentication, ACLs, network-filesystem coordination, a distributed lock, durable external side-effect settlement or power-loss guarantees. It is a fixed-roster prototype, not an untrusted SQLite parser.

## Native tests

```sh
python -S -B -m unittest test_task_graph_store -v
```

24 races (eight per three cases) spawn 48 actual competing Python processes with identical expected tokens, covering disjoint field updates to the same task, opposite dependency edges, and close versus add dependency. Each race admits exactly one writer and rejects one stale writer; the independent read of the file after both processes exit matches the accepted proposal and revision. A fresh explicit combined proposal is accepted on the current token, while stale/wrong-store tokens and invalid graphs do not mutate the store. A separate killed-writer fixture uses a native uncommitted SQLite transaction; an independent reader sees the previous graph both before and after process termination, and a subsequent valid commit succeeds. This establishes the tested local process boundary, not arbitrary fault or distributed durability.
