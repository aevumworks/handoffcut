# Tool text part ownership before sending a model request

A tool can return the right bytes yet the next model request can group
them with the wrong source. Motivated by
[Google ADK #9164](https://github.com/google/adk-python/issues/9164).

Actual ADK 2.17.1 and google-genai 3.12.0, local fake LLM and genuine
InMemoryRunner, artifact service, multimodal tool-result plugin and
load_artifacts. No external model or API key. Two retention modes ×
three call layouts, always inspecting the fake model's second request.

| Layout | next_model_call | session |
|---|---|---|
| Only render_chart | Correct | Correct |
| render_chart then load_artifacts | Wrong content | Wrong content, twice |
| load_artifacts then render_chart | Wrong content | Wrong content, twice |

The function response group still exists and carries result data.
The separate direct text part is attached to the artifact content in
all four mixed cases; in session mode it appears there twice in these
actual requests. The receipt checks **direct text parts only**, not
embedded result strings. This is an observed one-turn failure, not a
claim about later session retention or model behavior.

## Independent acceptance before an outbound call

Supply an independently prepared plan with the **ordered response IDs**
of a single intended user function-response content and the ordered,
distinct direct text results. Input is a serialized contents list as
received by a model callback. The receipt requires that all declared
IDs occur exactly once together in that group, no extra response IDs
in that group, and each approved direct text occurs exactly once,
in that group and approved order. It never rewrites a tool or model
request; an ambiguous or wrong receipt is a reason to stop and inspect
before sending. Output uses text SHA-256, not text itself.

This is scoped to unique actual response IDs and exact text parts, not
a general multimodal media receipt, semantic attribution or a proof of
source authenticity. Use a separate approved plan from actual tool
execution. Repeated identical strings across different contexts are
ambiguous and rejected rather than guessed.

```sh
python -S -B tool_part_owner_receipt.py tool-part-owner-demo/chart-only-plan.json tool-part-owner-demo/chart-only-actual.json --plan-sha256 d65ab45c4504a256c82d46da4b81eb776caf11c5c4e5818b70567bea71609f2c
python -S -B tool_part_owner_receipt.py tool-part-owner-demo/mixed-artifact-plan.json tool-part-owner-demo/mixed-artifact-actual.json --plan-sha256 c41530cfb4d18390fbdfcba9e0cc4be870977dd349941ab15626503f55157918
python -S -B tool_part_owner_receipt.py tool-part-owner-demo/session-mixed-plan.json tool-part-owner-demo/session-mixed-actual.json --plan-sha256 c41530cfb4d18390fbdfcba9e0cc4be870977dd349941ab15626503f55157918
```

Actual captured files: first exits 0, subsequent two exit 1;
malformed/unavailable input exits 2. Three dependency-free regression
tests and pinned native replay. No upstream patch claim.

For an explicitly staged alternative (no session retention), see [Current-turn text attachment](TOOL-PART-ATTACH.md).
