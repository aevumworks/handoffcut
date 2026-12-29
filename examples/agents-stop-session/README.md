# A stopped streamed run can lose completed tool receipts

This is an independent **offline** receiver-admission experiment motivated by
[OpenAI Agents JS issue #3170](https://github.com/openai/openai-agents-js/issues/3170).
The reporter already proposed upstream fixes; this does not duplicate their PR,
modify the SDK, or test those fixes.

The actual npm SDK `@openai/agents@0.25.0` (zod 4.6.7, locked dependencies,
Node 24.24.0) runs a scripted model and a fictional tool that only appends
a marker to an array. No API key, real service operation, or provider request
is used; tracing is disabled. Both native MemorySession and a separate serial
local JSON Session reopened before the next run are exercised.

| First run | Completed independent markers | Persisted tool results | Saved history agrees |
| --- | ---: | ---: | --- |
| Stop before first model response | 0 | 0 | yes |
| Stop during request after one completed tool | 1 | 0 | no |
| Stop during request after two completed tools | 2 | 0 | no |
| Ordinary completed two-tool run | 2 | 2 | yes |

The fixture runs each row for both backends with and without a narrow
independent ledger check: 16 cases. Four baseline follow-ups in the
after-effect cases receive history missing the call and result. The
deliberately scripted follow-up then repeats the first marker, causing a
real duplicate append to the fictional array. The corresponding four gated
runs decline to start the next run, while eight matching controls continue.
The actual SDK model input and local fictional ledger, not the run
completion promise alone, determine these outcomes.

The replay now uses the independent CLI below before invoking the follow-up,
and on the actual first follow-up model input; its results agree with the
separate fixture-only comparison. The gate compares exact completed call/result
pairs and marker IDs for this one fixture tool. It does **not** establish a general session protocol, durable
external effect settlement, safe replay, repair, authorization, or how a live
model would behave. The custom JSON session is serial and local, not a
production transactional store. A refused continuation requires separate
reconciliation; do not automatically rerun a missing call.

```sh
npm ci --ignore-scripts --no-audit --no-fund
node replay.mjs
```

Compare against [observed.json](observed.json). CI installs the pinned lock and
checks the full structured output. This study uses independently authored
fictional markers, not the service-restart example in the upstream report.

## Use an independent completed-effect roster (Python only)

From the repository root, use the committed [fictional effect contract](effect-contract.json)
and ordinary SDK-shaped [complete](history-match.json) or [missing](history-missing.json)
history window:

```sh
python -S -B session_effect_receipt.py examples/agents-stop-session/effect-contract.json examples/agents-stop-session/history-match.json --require-contract-sha256 fffa1d120d12c83a300484efd53b2239e7e632b4e0e10c44e7d16acd3517fc46
```

The complete control exits 0. Replace the history path with
`history-missing.json` to observe exit 1. Invalid evidence or a wrong
independently pinned receipt exits 2 with no verdict. Supply a receiver-side
effect roster assembled independently **before reading the disputed history**.
Each record identifies the call ID, tool, SHA-256 of its exact UTF-8 JSON
argument object text and SHA-256 of the exact UTF-8 text result. It must cover
the selected window completely, including both session and checkpoint IDs.

The capture explicitly declares its completeness, and it must contain all
ordinary tool calls/results within that selected window. Duplicate, orphan,
unexpected, non-completed or changed pairs fail; result must follow its
call, while different call IDs may interleave or reorder. Ordinary messages
are not effect proof. Other item kinds and non-text results are unsupported.
The CLI reports counts, ordinals, reasons and the contract digest without
returning raw arguments or result text. It does not attest completeness,
prove receiver effects, modify session history, or authorize replay.

The actual SDK replay constructs the independent fixture ledger before it
reads the saved history, using the known fictional call IDs; it does not
claim that all SDK tools expose independent authoritative call IDs.

## Approval-pause boundary: new messages are not new runs

[Agents JS issue #3199](https://github.com/openai/openai-agents-js/issues/3199)
describes another session boundary. We independently ran actual
`@openai/agents` 0.25.0 and its locked OpenAI JS 7.82.1 using a fictional
ChatCompletions model and an in-process mock fetch. No provider requests
or real tools were used. The fake receiver enforces contiguous
tool-call/result correspondence; its 400 is deliberately simulated.

Three scenarios use the same approval-gated local array append:

| Handling a new message during the pending approval | Persisted boundary after resume | Next mock request |
|---|---|---|
| Start a new run on the same MemorySession | invalid (message inside call/result group) | 400 |
| Use the paused RunState's addInput | settled | 200 |
| Defer the independent message | settled | 200 |

The intermediate same-session new run does not include the pending call
on its actual wire request. In all three cases the fixture effect was
executed exactly once after scripted approval; this study does **not**
claim a duplicate effect occurred. The risk is that a new model call
does not receive the pending call, and that the persisted adjacency
can later become invalid. The two controls preserve the correspondence.

The standalone `session_approval_boundary.py` reads a captured SDK
session item list, checks unresolved call IDs and the ordering boundary,
and distinguishes settled, pending and invalid. A caller can hold or
queue a new same-session request while a pending result is outstanding.
A digest binds the specific captured snapshot, not freshness or session
ownership. This is not a lock, automatic approval, authorization,
general history validator or recovery procedure. Only the supported
message/function-call/function-result shape is accepted; other item
kinds are refused. Use the application’s own approval and session-owner
mechanisms, including actual concurrency control.

```sh
python -S -B session_approval_boundary.py snapshot.json \
  --require-snapshot-sha256 <approved-snapshot-digest>
```

Exit 0 = settled supported boundary, 1 = pending/invalid, 2 = unsupported
or unavailable evidence. Neither a settled nor a pending result grants
permission to dispatch or approve a tool.

From the repository root, reproduce with the existing locked fixture:

```sh
python -S -B -m unittest test_session_approval_boundary -v
cd examples/agents-stop-session
npm ci --ignore-scripts
node approval-boundary.mjs
```

[Recorded results](approval-boundary-observed.json).
