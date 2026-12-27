# Same valid argument bytes, different SDK stream outcome

This is a reproducible extension of [upstream OpenAI Python issue #4308](https://github.com/openai/openai-python/issues/4308), not a new bug claim. The issue and its commenters already identified the missing JSON-whitespace guard. This experiment varies **application-level SSE deltas**, not transport packet boundaries, and shows why a regression test that only changes HTTP byte chunk size can miss a failure.

The real Python SDK 3.76.1 and HTTPX2 2.18.2 receive 96 invented responses in an in-memory mock transport. Six JSON whitespace prefixes, two delta layouts, presence or absence of a separate role-only event, raw strict schema or typed Pydantic tool, sync or async. Each case has complete valid UTF-8 JSON arguments and an authored `tool_calls` finish event; no tool is dispatched.

| Logical event layout | SDK successes | Early partial JSON EOF |
| --- | ---: | ---: |
| First event is the tool call, fused arguments | 24 | 0 |
| First event is the tool call, split arguments | 24 | 0 |
| Separate role event, fused arguments | 24 | 0 |
| Separate role event, split arguments | 4 | 20 |
| **Total** | **76** | **20** |

For each prefix, the exact full argument SHA-256 is identical across all layouts. Successful controls verify the actual parsed value, raw argument text, single arguments-done event and finish reason. The first tool event is handled differently when it initializes the snapshot. A stream with a separate role event followed by a whitespace-only argument fragment reaches the partial JSON parser and fails before the valid object and finish event. This is not an HTTP transport failure.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-argument-layout-replay.py
```

[96 frozen observations](openai-argument-layout-observed.json) are compared in offline CI. The reproduction is deliberately pinned to the affected version and requires no API credentials, real endpoint or model. The practical guidance is to test both role-first and tool-first SSE layouts before relying on typed streaming, preserve the raw deltas in diagnostics, and require completion evidence before invoking tools. Do not silently strip arbitrary Unicode whitespace or treat a partially parsed object as a complete action. No change to OpenAI's upstream repository has been submitted.

## A receiving-side acceptance path for a known approved action

A second public SDK path, `chat.completions.create(..., stream=True)`, receives the exact same 96 fictional wire histories without the eager partial JSON parser. Retain actual received tool deltas, then independently check the preapproved tool owner/name, exact argument digest and choice finish with [tool_owner_receipt.py](../tool_owner_receipt.py). Only then check final JSON (reject duplicate members) and the fixture's exact one-string-field schema. **96/96** satisfy those independent checks, including every one of the 20 typed-stream interruptions. This is a diagnostic control, not an automatic retry or an invitation to disable validation.

Six negative controls run through both sync and async raw SDK streaming: missing finish, wrong finish, wrong caller ID, schema-valid wrong value, wrong value type and duplicate key. All 12 are refused. A schema-valid object alone cannot establish approval or completion. The known digest is authored separately from the observed stream; do not derive approval from whatever bytes arrive. The fixture does not implement general JSON Schema, prove receipt of the SSE DONE marker, test a real server or authorize/execute any action.

This provides a portable way to compare parser failure against independently witnessed complete raw delivery for a **previously known/approved** call. In production, unknown arguments still require independent validation and authorization; raw stream completion alone is not adequate.
