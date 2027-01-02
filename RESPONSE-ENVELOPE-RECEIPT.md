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
