# An HTTP 200 is not a qualified Chat Completions JSON envelope

OpenAI Python issues [4586](https://github.com/openai/openai-python/issues/4586)
and [4587](https://github.com/openai/openai-python/issues/4587) report
error-only success bodies and blank JSON bodies. With the real
OpenAI 3.76.1 / httpx2 2.18.4 stack, our in-process fictional transport
tested 15 cases in each of sync and async modes, ordinary and raw
response paths (60 actual SDK requests, no network).

Of the 24 deliberately disqualified mode/case combinations, 16 ordinary
SDK calls returned ChatCompletion-shaped objects (including six with
no choices); six raised JSONDecodeError and two raised BadRequestError.
All six structurally valid controls parsed and passed the independent
receipt. Malformed JSON, duplicate keys, error members, missing or
duplicate choices, invalid terminal-reason/role shape, and wrong
HTTP status/media type are differentiated.

The non-streaming raw-response path can be inspected before parsing:

```python
from chat_json_body_receipt import review

# raw is the caller's existing with_raw_response Chat Completions response
receipt = review(raw.http_response.content, raw.status_code,
                 raw.http_response.headers["content-type"], expected_choices=1)
if not receipt["envelope_qualified"]:
    raise ValueError(receipt["reason"])
completion = raw.parse()
```

Handle HTTP errors separately as the SDK already does. This read-only
receipt checks already captured UTF-8 JSON bytes (4 MiB budget), status,
JSON media type, basic completion identity, explicit expected choice
count and indices, assistant role and known terminal reasons. It
rejects any error member, including null, under this narrow policy.
It returns only digest and classification, not response text. It does
**not** cap upstream HTTP buffering, validate all response schema
members, judge content, treat length truncation as business success,
authorize tool calls, or authorize retries. It does not call any API.

Run `python -B examples/openai-chat-json-body-replay.py` with the
pinned SDK packages for the fictional transport evidence.


## Try the standalone command without installing the SDK

From a source checkout, run:

```sh
python -S -B examples/try-chat-json-body.py
```

Ten synthetic capture decisions verify the real command, including a
stale capture digest. To inspect your own trusted saved capture:

```sh
python -S -B -m chat_json_body_receipt response.body --status 200 --content-type application/json --expected-choices 1 --require-body-sha256 APPROVED_CAPTURE_SHA256
```

The pin must identify the exact captured bytes, not establish that a
server sent them. Status, MIME type and choice count are explicit
caller-provided evidence. Exit 0 is a qualified envelope, 1 is
a structurally disqualified envelope, 2 is unavailable/unapproved
capture. No response text is printed, and the source is not modified.
