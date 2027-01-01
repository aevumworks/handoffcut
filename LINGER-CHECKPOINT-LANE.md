# Persisted checkpoint versus shared revision publication

An operation can report failure after its individual checkpoint has already
been written. When different records share a revision marker, a keyed
publication lane can serialize work on that marker without making all
independent subjects wait behind one another.

```js
import { createTargetLane } from "./same_target_lane.mjs";
const run = createTargetLane();
// The caller provides a stable target identity and the actual operation.
await run(targetKey, () => performPublication());
```

The helper is in-process only. It neither writes files nor performs retries,
cross-process locking, crash durability or path canonicalization. It uses
the caller's stable explicit key; an earlier rejected action cannot poison
later work on that key. Actual file ownership, filesystem locks, authorization
and error policy remain the responsibility of the caller.

## Actual source-derived checkpoint experiment

[Linger issue 2172](https://github.com/simplexai-labs/linger/issues/2172)
reports Windows EPERM when concurrent checkpoint writes update
memory.revision. The reporter intends to work on a fix; this is not a
competing upstream PR.

At exact public commit
[04b08a01d](https://github.com/simplexai-labs/linger/tree/04b08a01da0ca2b2b519cdc07c99a90f95be0c0b)
we execute the pinned writeSessionlyCheckpoint, markMemoryChanged,
writeAtomicJsonFile, and ensureDir source functions in Node 24. Subject
paths and lock checks are controlled dependencies. Actual local Linux
filesystem writes and renames are used; an artificial same-target EPERM
is injected only when marker renames overlap. It is not reproduction of
Windows OS behavior or actual Linger directory-lock semantics.

Eight groups per strategy, four checkpoints for each of two independent
subjects (64 total). In the observed original run, all 64 checkpoints
persisted, 16 calls fulfilled and 48 rejected at the artificial revision
contention. Serializing only marker renames by target let all 64 fulfill.
The original individual checkpoint JSONs stayed exact, temporary files
were absent in both cases, both marker lanes overlapped during the control,
and calls to the controlled lock-check hook remained equal (256 each).
The failure count is specific to the artificial contention rule and
scheduling, not a production or Windows failure rate. Native CI validates
the behavioral invariants rather than exact timings or conflict counts.

```sh
node --test same_target_lane.test.mjs
curl -fL https://raw.githubusercontent.com/simplexai-labs/linger/04b08a01da0ca2b2b519cdc07c99a90f95be0c0b/apps/node-services/src/memory/sessionly-checkpoint.ts -o upstream-checkpoint.ts
curl -fL https://raw.githubusercontent.com/simplexai-labs/linger/04b08a01da0ca2b2b519cdc07c99a90f95be0c0b/apps/node-services/src/memory/fs-utils.ts -o upstream-fs.ts
node linger_checkpoint_native.mjs upstream-checkpoint.ts upstream-fs.ts
```

[Observed controlled filesystem run](linger-checkpoint-observed.json).
