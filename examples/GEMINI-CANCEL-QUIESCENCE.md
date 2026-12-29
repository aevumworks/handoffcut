# A cancelled tool status is not proof of cancelled work

[Gemini CLI #31156](https://github.com/google-gemini/gemini-cli/issues/31156)
describes a cancellation propagation problem. We reproduced using the
actual public `@google/gemini-cli-core@0.74.1` Scheduler, state manager,
policy engine, and tool executor, with injected fictional configuration.
The only tool records an in-memory marker; no file modifications,
credentials, user tools, network calls or model inference. SDK usage
telemetry is disabled.

Nine calls (three repetitions of each case) all reported cancelled:
- Native cancelAll: no abort signal observed, marker written after
  cancellation request in 3/3.
- Caller-owned abort before cancelAll: cooperative tool acknowledges
  abort and settles without marker in 3/3.
- Caller-owned abort, deliberately noncooperative tool: marker still
  written after cancellation request in 3/3.

In this release all nine returned results after the tool settled; this
experiment does **not** claim effects after the returned result.
The receipt requires a trace from one already-started tool, explicit
abort acknowledgement, settlement before reported cancellation and
no observed effect after cancellation request. It correctly qualifies
only the three cooperative controls. It cannot authenticate the history,
prove absence of unobserved effects, undo changes, or authorize retry.

```sh
npm install --ignore-scripts --no-audit --no-fund --prefix /tmp/cancel-test @google/gemini-cli-core@0.74.1
python -B examples/gemini_cancel_quiescence_check.py /tmp/cancel-test/node_modules/@google/gemini-cli-core
python -S -B -m unittest test_tool_quiescence_receipt
```

[Native trace](gemini-cancel-quiescence-observed.json).
