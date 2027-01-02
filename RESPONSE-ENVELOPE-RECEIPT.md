# A returned SDK object is not necessarily a successful content envelope

The reported Python SDK cases [#4586](https://github.com/openai/openai-python/issues/4586)
and [#4587](https://github.com/openai/openai-python/issues/4587) concern error-shaped
or malformed successful HTTP responses. A harness must distinguish transport
status, valid JSON, the actual response envelope, terminal states, tool requests
and usable content, rather than treating "the SDK returned an object" as success.

The offline replay uses an actual OpenAI SDK and HTTPX2 mock transport with
a dummy key, a fictional local.invalid host and retries disabled. No network,
OpenAI service, provider, credentials or model execution is involved.
Across SDK 3.76.1 and 3.77.0, Chat Completions and Responses each receive
11 synthetic HTTP response bodies (44 actual mock request invocations).
12 blank/whitespace/truncated bodies produced plain JSONDecodeError, 4
non-2xx responses produced RateLimitError, and 28 returned SDK objects.
Only four of those returned objects carried the approved completed text
envelope in this particular fixture set; 24 returned objects were
provider errors, invalid or empty envelopes, incomplete/failed outcomes,
or explicit pending tool calls. In particular a legitimate failed Responses
object with ID and status is not the same as a provider error-only body.
[3.76.1 observed verdicts](response-envelope-376-observed.json) ·
[3.77.0 observed verdicts](response-envelope-377-observed.json).

The independent read-only bounded response classifier takes actual
non-streaming HTTP status, response type and raw JSON body:

```sh
python -I -S response_envelope_receipt.py body.json --status 200 --kind responses
```

The narrow classifier labels the observed response shape (including tool
pending, incomplete, failed, cancelled, invalid JSON or empty output),
not task correctness or factual quality. It admits a nonempty completed text
envelope in the selected simple JSON profile. No full SDK schema validation,
SSE processing, arbitrary multimodal output, automatic retry, model fallback,
response translation or live provider guarantee. Malformed and duplicate JSON
fields are refused. Max 2 MiB input. It prints no error-body text or credentials.
Exit 0 admitted text envelope, 1 other known outcome, 2 unavailable evidence.
Use actual captured HTTP data and explicit application policy; do not replay
failed requests automatically because side effects may already have happened.

```sh
python -S -B -m unittest test_response_envelope_receipt
python -B response_envelope_native.py
```

## Opt-in raw-before-parse SDK wrapper

The public SDK `with_raw_response.create` path permits validating the
received non-streaming body before invoking ordinary SDK parsing. For
application-owned trusted clients:

```python
from response_envelope_gate import request_once

receipt, parsed = request_once(client, "responses", model=selected_model,
                               input=approved_input)
# Only the admitted completed-text envelope produces a parsed object.
# Treat every other outcome explicitly in the application.
```

This narrow wrapper sets `max_retries=0` on a client variant for the one
requested call and does not retry or call a fallback itself. It preserves
the caller's choice of endpoint/credentials, never executes a tool, and
returns no raw error messages. It handles known SDK/HTTP errors as
non-admitted results. It does not change an outer application's retry
behavior, limit SDK network buffering, or guarantee that a successful
text envelope represents a successful task. For arbitrary tool call or
multimodal application flows, use a policy designed for those outputs
rather than this strict completed-text gate. Streaming is refused before
the request.

Actual public `with_raw_response` tests on SDK 3.76.1 and 3.77.0, same
44 fictional HTTP bodies as above, each invokes the local mock transport
exactly once (even though the caller's default retry setting is not zero).
Only the four previously approved content envelopes reach SDK parsing;
the remaining 40 receive explicit non-admitted classifications. A
separate mock transport connection failure is reported as SDK error,
one request, and the streaming refusal makes no request. No paid model
or network involved. See [3.76.1 gate](response-envelope-gate-376-observed.json)
and [3.77.0 gate](response-envelope-gate-377-observed.json).

```sh
python -B response_envelope_gate_native.py
python -B -m unittest test_response_envelope_gate
```

## Replay the original raw HTTP fixture bytes offline

[Download the 39 KiB kit](response-envelope-kit.zip). It includes the exact
22 fictional raw HTTP body fixtures used by the mock transports, their
pinned metadata/outcome manifest, all 88 recorded SDK and gate observations,
the two tools and a standalone replay. The earlier native fixture
function is now shared with the kit builder; all 22 raw bodies were
verified byte-identical to its original definition. No SDK or network is
required for captured receipt replay. The optional SDK gate still requires
an installed SDK and application-owned client. Extract to an empty directory
and follow README.md. This is evidence of recorded behavior, not a claim
that replay executes a fresh native request.
