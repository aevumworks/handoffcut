# A cancelled tool status is not proof of cancelled work

**Try the captured native traces with Python only:** download the repository source and run

```sh
python -S -B examples/try-cancel-quiescence.py
```

No Node, SDK, model, package install or network needed. The trial invokes
the actual receipt CLI nine times against pinned recorded traces; three
scoped cancellations pass, six unsafe scopes fail, and nine stale plan
pins are refused. The capture is historical evidence, not a new live run.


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

## Cancellation scope across concurrent schedulers

A second native fixture starts two independent schedulers behind a
deterministic barrier. Both intentionally use the same local call ID,
but distinct scheduler owners. Only agent-A is asked to cancel.
Nine pairs (18 actual calls) distinguish the following:

| Cancellation mechanism | A stops its marker | B completes its marker | Pair qualified |
| --- | --- | --- | --- |
| Native cancelAll | 0/3 | 3/3 | 0/3 |
| Separate caller-owned abort controller for A | 3/3 | 3/3 | 3/3 |
| Shared abort controller | 3/3 | 0/3 | 0/3 |

The pair receipt binds the intended target and sibling by the full
(owner, local call ID) tuple, rejects duplicate/missing/wrong identities,
and qualifies only an observed safe target cancellation plus the
independently requested sibling's successful continuation. It is not
a general scheduling policy: shared cancellation may be intentional
in other tasks. Both fixture workers are already started and cooperate
with the abort signal. This is not a test of an actual model subagent,
external tool effect, or provider request.

```sh
python -B examples/gemini_cancel_quiescence_check.py /tmp/cancel-test/node_modules/@google/gemini-cli-core --pair
```

[Captured concurrent pair traces](gemini-cancel-quiescence-pair-observed.json).

### Check your own admitted pair trace

The approved JSON contains the literal contract
`"single-target-one-marker-sibling-v1"` and `target` and `sibling`
owner/local-call-ID pairs. The captured JSON contains
`plan_sha256` and `workers`: two records with
`owner`, `call_id`, `status` and ordered `events`. Pin the plan
independently from the observed output.

```sh
python -S -B tool_quiescence_receipt.py approved.json observed.json --require-plan-sha256 APPROVED_SHA256
```

Exit 0 qualifies the narrow scope; 1 observed mismatch; 2 invalid or
unavailable evidence. This strict one-marker sibling contract is for
a controlled test, not general tool semantics or retry authorization.
Neither file is modified. The stored trace is not independently
authenticated by a plan digest.
