# Check shared-context restoration when tracing processors are composed

[OpenAI Agents Python issue #6683](https://github.com/openai/openai-agents-python/issues/6683)
discusses processor registration and unwind order. Current installed
Agents SDK 0.30.0 exposes processor snapshots and removal, but its native
SynchronousMultiTracingProcessor still invokes end callbacks in registration
order. This is an independent application-level receipt, not an SDK patch.

Ten controlled callback histories run through the actual SDK aggregator.
Invented processors attach and reset tokens of one Python ContextVar, whose
initial value is `root`. No model, API, exporter or production telemetry
is involved. The independent receipt requires explicit starts, LIFO ends,
paired identities and restoration of the original value.

| Controlled history | Receipt | Final value |
| --- | --- | --- |
| One processor | pass | root |
| Two / three, default order | fail | stale processor |
| Two, nested span, default order | fail | stale processor |
| Two, reverse order, ordinary / nested | pass | root |
| Remove one midway, reverse current list | fail | stale processor |
| Add one midway, reverse current list | fail | root (orphan end) |
| Remove / add midway, end original snapshot | pass | root |

The snapshot controls use separate local aggregator instances and explicitly
change their processor lists before end callbacks. They are a diagnostic
comparison, **not** a recommendation to mutate the global processor registry
mid-run. A production design would need per-scope membership and compatible
callback semantics. LIFO is required only under the shared-stack contract;
independent processors need not use a shared context variable.

Use `trace_scope_receipt.review(events, approved_starts, root="root")` with
instrumented start/end events, each carrying scope, processor, phase, before
and after. The observed root value alone is insufficient to show every
start was paired with its own end. The receipt assumes independently trusted
event capture; it cannot establish how arbitrary tracing processors behave,
or guarantee safe dynamic reconfiguration.

```sh
python -m pip install openai-agents==0.30.0 openai==3.76.1
python examples/agents-trace-scope-replay.py
python -m unittest test_trace_scope_receipt -v
```

[Normalized actual callback observations](agents-trace-scope-observed.json)
contain only the invented scope IDs and values.
