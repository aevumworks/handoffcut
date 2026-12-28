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

The gate compares exact completed call/result pairs and marker IDs for this
one fixture tool. It does **not** establish a general session protocol, durable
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
