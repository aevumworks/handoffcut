# Snapshot option selection is separate from snapshot delivery

[Agents JS #3258](https://github.com/openai/openai-agents-js/issues/3258)
reports client-level snapshot settings being overridden on session
creation. The reporter already provides a proposed fix. We independently
calibrated two pure fragments from the pinned official source:
[resolveSnapshotSpec](https://github.com/openai/openai-agents-js/blob/dc4d893ade98dc123f4a3f7ecd7a89d4b2783d02/packages/agents-core/src/sandbox/runtime/manager.ts#L2536)
and the ordinary options merge in
[UnixLocalSandboxClient.create](https://github.com/openai/openai-agents-js/blob/dc4d893ade98dc123f4a3f7ecd7a89d4b2783d02/packages/agents-core/src/sandbox/sandboxes/unixLocal.ts#L1295).
The full source file hashes are checked before extracting and running
only those option-selection expressions on fictional objects.

For the explicit fixture policy run.snapshot > run.options.snapshot >
client snapshot > local default, each level can be absent, local,
remote or noop. The 64 actual JavaScript fragment executions produce 15
origin disagreements, of which 10 also change the backend category.
The other five select the same category from the wrong level. The
independent fixture checks both category and origin; a category-only
comparison misses the latter differences. This is not a run of the
full Agents SDK, a remote store or actual session creation, and the
chosen precedence is the approved fixture contract, not a claim about
all SDK configurations or actual user storage.

```sh
python -S -B snapshot_option_receipt.py examples/snapshot-option-plan.json examples/snapshot-option-observed.json --require-plan-sha256 bfe4b85d7cbd5d53e3a19e570186fc4786a6d0123855b87adadbb57203b827a0
python -O -S -B -m unittest test_snapshot_option_receipt
```

For independently retained selected projections, the JSON plan and
observations each contain a cases list with unique id, backend
(local/remote/noop), and origin (run/run_options/client/default).
The receipt compares exact rosters and both fields, not store contents,
runtime behavior, actual workspace identity, or storage delivery. It
does not load, create, resume, dispatch or delete sessions, and does
not call APIs. Exit 0 match, 1 known difference, 2 invalid or unknown
evidence. It is deliberately separate from a real snapshot restore test.
No duplicate upstream PR is submitted.
