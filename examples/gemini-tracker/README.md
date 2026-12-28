# Two successful task mutations can leave the wrong receiver graph

Google Gemini CLI [issue #31115](https://github.com/google-gemini/gemini-cli/issues/31115) reports lost updates and circular dependencies from parallel task-tracker calls. The reporter already has a scheduler-side candidate. This independent replay explores its stated boundary: two separately constructed TrackerService instances sharing the same temporary task directory. Serializing calls in only one scheduler does not coordinate both instances.

The test runs the **actual pinned TrackerService and schema** at commit [65067659d](https://github.com/google-gemini/gemini-cli/tree/65067659da4db7a7f354379b7aa118b3cf2b749a/packages/core/src/services), with Node 24, Zod 3.25.76 and esbuild 0.25.12. Only the diagnostic logger/events imports are replaced with inert stubs; filesystem reads, validation, schema and writes are upstream code. A deterministic test barrier pauses both calls immediately before their original saves, then orders the real saves, excluding torn writes from the experiment. The comparator reads settled JSON independently rather than trusting updateTask's return. Each selected interleaving is repeated 20 times; there is no live model, upstream patch, or prevalence estimate.

| Explicit requested ordering | Concurrent calls fulfilled | Receiver matches | Shared serialized control |
|---|---:|---:|---:|
| Update status, then add dependency | 40/40 | 0/20 | 20/20; both succeed |
| A depends on B, then B depends on A | 40/40 | 0/20 | 20/20; second rejected |
| Add an open dependency, then close its task | 40/40 | 0/20 | 20/20; close rejected |

In the first case the later save loses the status change; in the second both files retain a two-node cycle; in the third the close overwrites the dependency. A single in-process shared FIFO covering both instances orders the entire read/validate/write operation and removes all 60 mismatches **in this fixture**. It is not a cross-process lock, crash-safe commit, or proposed complete upstream patch. Cross-process coordination would need a transactional writer or equivalent shared compare-and-commit design; a per-task lock alone would not protect cross-task dependency cycles.

The reusable `graphReceipt(expected, observed)` in [graph-receipt.mjs](graph-receipt.mjs) checks exact approved status and dependency-set memberships, missing/extra task IDs, missing edges, closed-to-open edges and cycle-blocked tasks (including downstream nodes). It trusts neither acknowledgements nor a copied approval derived from the final graph. It uses bounded local arrays, iterative graph traversal and counts. It does not authorize a retry, task close, or external action, and requires the caller to capture a settled independent graph. It does not establish crash durability, snapshot atomicity or task semantics beyond those explicit fields.

## Repeat

From the HandoffCut source root, with Node 24, npm, curl and standard Linux tools:

```sh
node --test test/task-graph-receipt.test.mjs
bash examples/gemini-tracker/replay.sh > replay.json
cmp replay.json examples/gemini-tracker/observed.json
```

The replay checks both exact SHA-256 source pins, uses a fresh temporary directory, installs the pinned compilation dependencies without lifecycle scripts, and deletes only its own generated fixtures. [Recorded observations](observed.json) contain counts, no task IDs. The upstream issue and original source are credited; no duplicate issue or PR is submitted.
