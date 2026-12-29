# Successful structured response can silently lose a selected field

[OpenAI Python issue #4585](https://github.com/openai/openai-python/issues/4585)
reports a plain-text override that still invokes the original JSON parser.
We independently replayed the actual SDK 3.76.1, httpx2 2.18.2 and Pydantic
2.14.4 using fictional in-memory HTTP and SSE. No network transport, real
credential, provider response or paid request is used.

A second boundary matters even without an exception: the approved
extended schema contains `answer` and `number`, and the transmitted JSON
schema and mock response both contain them. With the old `Answer` parser,
all four sync/async parse/stream calls return successfully and preserve the
raw JSON text, but the parsed model silently lacks `number`. Pydantic's
ordinary extra-field behavior and the SDK's selected parser together create
this projection discrepancy. Explicit `parse_as=Extended` works for
non-streamed parse; providing the matching `text_format=Extended` works
for both parse and stream. For a plain-text overlay remove the original
parser; explicit `parse_as=None` is also available for parse, not stream.

24 actual mock calls: 16 matching controls, four validation exceptions
for plain overrides, four silent projection mismatches for schema
extensions. The receiver receipt compares the exact approved and emitted
format plus the raw object against the parsed JSON projection, preserving
type distinctions including integers, floats and booleans. This is
opt-in for literal JSON objects only, not schema validation, semantic
equivalence or an assertion that all Pydantic transformations are wrong.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2 pydantic==2.14.4
python -B examples/openai-format-parser/replay.py
python -S -B -m unittest test_response_format_receipt
```

The immutable observed JSON records results, not private content. No
duplicate issue or upstream patch is submitted.

## Prevent this mismatch before dispatch in a restricted new-call path

The small dependency-free `fresh_format_args.build` helper deliberately
requires a caller-selected class or `None`, a new literal string input,
and a single format selection. It refuses arbitrary body overlays
(including `text`, `input`, and previous-response/conversation references)
and copies only a small allowlist of JSON options. Nothing is silently
rewritten. Use the returned arguments directly, without merging another
options dict afterward.

```python
from fresh_format_args import build

args = build(model="your-model", input_text="your input",
             output_model=Extended, extra_body={"metadata": {"kind": "report"}})
# Both client.responses.parse(**args) and client.responses.stream(**args)
# use the selected parser. Passing output_model=None selects plain text.
```

The helper is intentionally not a drop-in SDK wrapper, history/configuration
update implementation, tool-input validator, or general schema checker.
The native guarded replay verifies twelve allowed sync/async parse/stream
calls (plain, original schema, extended schema) preserve raw and parsed
intent, and twelve stale format/history overlay attempts are rejected
with **zero mock dispatches**. It uses actual request capture, not a
hypothetical parser assertion. The original 24-case replay remains
available to reproduce the unguarded failure.

```sh
python -S -B -m unittest test_fresh_format_args
python -B examples/openai-format-parser/guarded_replay.py
```
