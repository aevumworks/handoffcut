# Explicit endpoint parameters are not completion evidence

[OpenAI Agents SDK issue #7093](https://github.com/openai/openai-agents-python/issues/7093)
reports that official regional endpoints are treated differently from
the global endpoint. Actual openai-agents 0.30.0 with openai 3.76.1
was exercised in 18 entirely offline mock requests across
api.openai.com, eu.api.openai.com and a fictional third-party host,
with complete or truncated streams and three settings:
default, explicitly false store, and explicit wire fields.

The global SDK rejects incomplete streams, while the EU and fictional
host cases expose a final output from the incomplete stream. Merely
setting store=False preserves that field, but does not repair token
field or request usage differences. Explicit ModelSettings
store=False/include_usage=True/extra_args={"max_completion_tokens":256}
produces the selected request fields on all three mock hosts.
It still does not change the SDK's incomplete-stream behavior.
Eight of 18 projected requests satisfy this explicitly chosen wire
contract. Four complete results pass the full receipt; all nine
truncated streams are withheld, including six that the SDK regards
as final. The three complete default-mode outputs do not pass the
chosen request contract.
This is a local simulation, not a recommendation to send this
configuration to arbitrary providers.

The [official data-residency guide](https://developers.openai.com/api/docs/guides/data-residency)
documents regional endpoints and prohibits store=true for non-US
Chat Completions. Do not solve the token/terminal discrepancy by
turning on all global defaults for regional hosts. Our trial explicitly
requires false store for every selected mock endpoint; actual region
eligibility, caching, storage, tracing and account policy are separate.
No real request or key, trace export, actual service behavior or
data-residency certification is involved.

## Read-only acceptance gate

An independent caller approves a literal HTTPS chat-completions URL,
a completion-token limit, store policy (explicit_false or absent)
and cache-key presence policy (present, absent or either). A trusted
capture supplies exact URL, projected request fields, cache-key
presence only, independently observed selected finish reasons,
DONE/usage presence and SDK final-output state. No prompt, key or
cache-key value is required. Scope: one text choice with stop,
DONE and usage evidence, not tool events or general SSE parsing.
Absent and explicit null are separate policy states. This gate does
not itself dispatch, authorize a retry or prove capture provenance.

```sh
python -S -B endpoint_completion_receipt.py approved.json observed.json \
  --require-approved-sha256 <approved-plan-digest>
```

Exit 0 means selected request fields and completion evidence match;
1 means not ready, 2 invalid/unavailable evidence. A request can match
without a qualified final result. The example's mock capture parses its
own simple single-line SSE fixture; the gate is not a parser for
arbitrary network streams or a proof of terminal event ordering.

```sh
python -S -B -m unittest test_endpoint_completion_receipt -v
python -m pip install openai-agents==0.30.0 openai==3.76.1
python -B examples/agents-regional-endpoint-replay.py
```

[Actual 18 mock requests and verdicts](agents-regional-endpoint-observed.json).

## Raw wire order: independent of the projected terminal booleans

The optional mode additionally accepts a trusted captured SSE byte file
and its independently recorded digest. It observes the raw frames
before trusting the SDK's final result or projected terminal
booleans. For a single text choice, one stop must precede one valid
usage frame and the fully framed DONE marker; the response ID/model
must remain stable, and no later data frame or choice delta may exist.
The raw terminal summary must match the projected observation.

```sh
python -S -B endpoint_completion_receipt.py approved.json observed.json \
  --require-approved-sha256 <approved-plan-digest> \
  --wire-capture captured.sse --require-wire-sha256 <independent-capture-digest>
```

This narrow adapter accepts UTF-8 data-only frames (LF/CRLF, optional
initial BOM, comments and multiline data). Unknown SSE fields,
non-text choices, ambiguous JSON keys and malformed usage are
unsupported. Incomplete framing, duplicate terminal/usage, a changed
response identity or data after DONE are withheld. It never emits
captured content or IDs, validates no server identity beyond the
approved URL, and cannot prove that a partial capture is the full wire.

The actual same SDK with explicit wire settings ran eleven mock
streams on each of the global and EU endpoints (22 requests).
Twenty-one runs reported final output, including nineteen malformed
order/terminal cases. The previous boolean projection accepted eleven
of those malformed cases. The new raw adapter accepts only the two
valid controls. These are constructed controls, not an estimate of
real service failure rates. No provider request or private input
leaves the process.

```sh
python -B examples/agents-endpoint-wire-order-replay.py
```

[Actual order controls](agents-endpoint-wire-order-observed.json).
