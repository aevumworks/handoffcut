# Preserve observed stream errors even when iteration does not throw

[OpenAI Node issue #3287](https://github.com/openai/openai-node/issues/3287)
discusses in-stream errors whose exception lacks an HTTP status. The
HTTP response may already be successful at that point; inventing a
different HTTP status would change the observed transport evidence.

This closed replay uses the actual published Node SDK 7.82.1, Node
24.24.0, and a local replacement fetch function. It supplies eighteen
synthetic responses (two error codes, crossed with ordinary HTTP or
eight SSE framing/API surface combinations). Each makes exactly one
local fetch; no account, real API, model, action or retry is used.

    npm install --no-save --ignore-scripts --no-audit --no-fund openai@7.82.1
    node examples/node-sdk-error-handoff.mjs

The SSE fixtures consist only of the corresponding error frame; they
are not captured complete provider sessions. The results are:

| Observed response construction | SDK behavior | Error exception request ID |
| --- | --- | --- |
| HTTP 429 or 500, ordinary call | Appropriate subclass; actual HTTP status | preserved |
| HTTP 200, named SSE error (flat or nested), raw or helper | APIError; status absent | preserved |
| HTTP 200, data-only nested error, raw or helper | APIError; status absent | preserved |
| HTTP 200, data-only flat error, raw streaming iterator | yields error event, completes iteration | no exception |
| HTTP 200, data-only flat error, helper | APIError; status absent | absent |

Both invented provider codes survive in the yielded event or exception.
The raw iterator completing does not establish a successful operation;
a downstream journal that records exceptions alone would miss its
observed error event. The request ID is the same synthetic header in
all cases, including when the helper exception omits it.

For the limited archival question "which of the two supplied error
codes occurred?", the maximum deterministic lookup accuracies on
this exact eighteen-case roster are:

| Saved observation | Correct / total |
| --- | ---: |
| Exception status (or absent) | 10/18 |
| Exception code (or absent) | 17/18 |
| Exception code or observed yielded event code | 18/18 |

The replay computes these ceilings by grouping identical projections
and retaining the most common target label per group. The two raw
data-only flat cases have no exception, so both share a null
exception-code projection. All eighteen observed-code values agree
with the independently specified synthetic fixture labels. Two actual
runs produced identical JSON. These are fixture-specific information
bounds, not model accuracy, provider guarantees, or a classification
of all SDK errors. Do not use these observations to fabricate HTTP
statuses or infer that a retry/action is permitted. The experiment
does not propose modifying the SDK or assume actual service framing.
