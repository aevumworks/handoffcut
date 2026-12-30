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

## Optional exact decimal projection

The ordinary receipt compares standard Python JSON values after the raw
side has been parsed, so default binary64 decimal/exponent rounding can
be shared by both sides. This is not an SDK or provider defect claim.
Direct Python replay confirms that the ordinary receipt accepts
`0.10000000000000001` vs serialized `0.1`,
`9007199254740993e0` vs `9007199254740992.0`, and
`1e-400` vs `0.0` (plus a nested example). Use the explicit
`exact_decimal=True` option when the serialized decimal value must match:

```python
result = review(approved_format, transmitted_format, raw_output_text,
                parsed_json_object, exact_decimal=True)
```

The new verdict compares raw JSON decimal tokens to the decimal values
in the parsed object's actual JSON serialization without first converting
either side to binary64. It keeps integer/noninteger token classes,
booleans, strings and nested structure distinct. Mathematical equality
permits equivalent exponent or trailing-zero spelling, such as 1e-1 and
0.1. Scale, original spelling, and decimal signed zero are not additional
requirements, but all existing ordinary type and signed float-zero checks
still apply: overall acceptance requires *both* verdicts. Plain output or
missing result has no decimal verdict. The default mode's result shape
and behavior are unchanged. This checks delivery precision, not whether
a model's numeric answer was correct. Exact identifiers are often better
represented as strings.

```sh
python -S -B examples/openai-format-parser/decimal_replay.py
python -S -B -m unittest test_response_decimal_receipt
```

Twelve direct Python cases demonstrate four additional value-loss
rejections, positive equivalent-spelling/large-integer controls,
and original type distinctions. No SDK or provider call is made by this
decimal-only replay.

## Require one explicit completed final output

The SDK's convenient `output_text` concatenates every text part; it is
not necessarily a single JSON object. SDK 3.76.1 in our fictional HTTP/SSE
experiments **correctly excludes commentary from structured parsing**:
`output_parsed` chose the final parsed object in all commentary controls.
It does not itself certify a unique completed final message.

For a deliberately restricted application contract requiring one explicit
`final_answer` phase, use the read-only selector:

```python
from final_phase_receipt import select_final
# Provide the independently approved schema and exact observed wire format.
result = select_final(response, approved_format, transmitted_format)
print(result["message_id"], result["parsed"])
```

This requires a completed response, unique nonempty output IDs, explicit
phase on all messages, exactly one final assistant message with completed
status, one parsed text part, and exact raw-to-parsed JSON value projection.
The result includes the response/message ID and SHA-256 of the selected
raw text. It never executes tools and does not attest to a provider or
assert every legitimate Responses result uses explicit phases.
It deliberately rejects legacy phase-less messages.

Forty actual mock SDK calls (ten cases × sync/async × parse/stream)
produced:

* 16 admitted final-result controls; in 12 of these the SDK aggregate
  contained multiple JSON objects, while the selected final object was
  exact. SDK structured parsing itself selected the right final value.
* 24 disqualified cases: missing or unspecified final phase, two final
  messages, multiple final content parts, incomplete final message or
  duplicate output identity. In 18 of those calls the convenience parsed
  value was nonempty despite the disqualifying condition. The SDK already
  rejected duplicate identity on both stream calls and returned no parsed
  result in four no-final cases.
* The strict selector admitted only the 16 explicitly qualified outcomes.
  It is an application-specific policy, not a general SDK bug claim.

```sh
python -m pip install openai==3.76.1 httpx2==2.14.0 pydantic==2.14.4
python -B examples/openai-format-parser/final_phase_replay.py
python -S -B -m unittest test_final_phase_receipt
```

The immutable [captured report](final-phase-observed.json) contains
only fictional input and outputs. No hosted API call was made.

## No-install receiver-side review of a saved final result

The approved plan binds the expected response and final message IDs
(from independently retained metadata) and the approved wire format.
The captured response includes each message's owner, phase, state, raw
text and literal parsed projection. The new command verifies the separately
retained SHA-256 pins, reconstructs only the supported message-only view
and applies the same final selector. It emits hashes and a verdict, not
the response text or parsed values.

From the repository root:

```sh
python -S -B final_phase_review.py \
  examples/openai-format-parser/final-approved.json \
  examples/openai-format-parser/final-good.json \
  --require-plan-sha256 59bc71b580e062f5fdda41b6d532ef02145469af131470d276cf6c2b4076ecee \
  --require-capture-sha256 baeb83b38a9950eef611f1fd2a621905b678bc0d113170022db0d8461fd0d38f
```

The good capture matches; replacing the candidate with
`final-ambiguous.json` and its exact capture pin
`a0bd26001d0a1547f1b7a579ba36643f442b1d2dcfc0625beb7d1097d53a0dc7` yields exit 1 (two final messages).
Exit 2 denotes malformed, unsupported or unapproved capture.
Both pins are meaningful only if obtained independently of the candidate
being reviewed. The pins do not authenticate a provider or authorize
any downstream action.

`python -S -B -m unittest test_final_phase_review`
exercises 18 roster/control decisions using ten captured native case records
and eight additional identity, format, projection, and malformed/stale
controls: four matches, ten mismatches, four unavailable, plus two documented sample-file calls.
The capture replay repeats 40 actual mock SDK invocations and confirms
the matching parse/stream projections except for the known two rejected
duplicate-owner stream paths. Input is bounded to 2 MiB per file and
1,024 message/part entries; the policy excludes tool-call and refusal
output and arbitrary transformed model values.

## Background retrieval is a different parsing boundary

[OpenAI Python issue #2830](https://github.com/openai/openai-python/issues/2830)
describes the loss of the parsed wrapper when polling a background response.
In 48 intercepted sync and async SDK requests (24 creations and 24
retrievals, OpenAI 3.76.1, Pydantic 2.14.4), all retrievals returned a
plain Response without `output_parsed`. A local JSON parse of aggregated
`output_text` is not equivalent to selecting the completed final part.

| Closed fictional fixture set | Cases | Aggregate JSON parse matches expected value | Explicit bound final accepted |
|---|---:|---:|---:|
| Valid single completed final, optionally with commentary | 4 | 1 | 4 |
| Invalid or ambiguous status, identity, phase, or projection | 8 | 4 | 0 |

The aggregate control misses three valid outputs with plain-text commentary.
It accepts four invalid fixture classes: duplicate JSON member, incomplete
message, incomplete response, or wrong response ID. These are controlled
negative inputs, not reports that a real provider emitted them. The explicit
control checks the queued response identity, completed state, unique output
IDs and unique completed final message, one text part, strict local typed
parsing and the existing raw-to-parsed projection receipt against the
captured initial schema. This is an intentionally narrow application
contract, not a substitute for general SDK retrieval, and does not establish
a model's semantic correctness or authorize any external action.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2 pydantic==2.14.4
python -B examples/openai-format-parser/background_replay.py
```

The replay uses a fictional key and a mock HTTP transport with a socket audit
guard; it makes no provider requests. The report is checked in CI against
`background-observed.json`. No upstream fix or API behavior change is claimed.
