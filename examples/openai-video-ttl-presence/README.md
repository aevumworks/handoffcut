# An omitted nested setting is different from a null container

When copying provider settings into a new request, removing every null
is not equivalent to removing one nested field. [OpenAI Python #4582](https://github.com/openai/openai-python/issues/4582)
reports an inherited video-cache TTL serialized as explicit null; the
[referenced request schema](https://github.com/openai/openai-python/blob/253c13aa809269857f2f6f9164fe005b1d9b43a8/api_reference/openapi.transformed.yml#L79131-L79149)
ordinarily permits omitted TTL or explicit durations, while the outer
video breakpoint can separately be null.

This replay uses actual OpenAI Python 3.76.1, httpx2 2.18.2, Python 3.12.16.
One fictional video-reference input is sent via HTTP mock transport,
WebSocket fake send with a dictionary, or WebSocket fake send with the
SDK ResponseCreate model. No connection, DNS, video, inference, or paid
API is used. HTTP returns a fixed synthetic 400 to stop before any
response execution. The receipt verifies only the explicit scoped
declaration, not cache behavior, provider validation or billing.

| Case | Independent expected state | HTTP + WS dict + WS model |
|---|---|---|
| Nested TTL null (intended inherited) | member absent | 3 mismatches |
| Nested TTL omitted | member absent, object preserved | 3 match |
| Explicit 30m | string 30m | 3 match |
| Explicit 12h | string 12h | 3 match |
| Outer breakpoint null | outer null | 3 match |
| Outer breakpoint omitted | outer absent | 3 match |

The three failing calls preserve explicit nested null. The 15 controls
pass. All input dictionaries remained unmodified. This is a separate
offline calibration and general JSON receipt, not a competing SDK PR.

## Independently approve the structural intent

A path consists of typed string object keys and integer array indices
(zero-based). For example:

```json
{"schema":"handoffcut.json-field-presence.v1","checks":[
  {"path":["input",0,"content",0,"prompt_cache_breakpoint"],"state":"object"},
  {"path":["input",0,"content",0,"prompt_cache_breakpoint","mode"],"state":"string","value":"explicit"},
  {"path":["input",0,"content",0,"prompt_cache_breakpoint","ttl"],"state":"absent"}
]}
```

```sh
python -S -B json_field_presence_receipt.py approved.json received.json \
  --require-contract-sha256 APPROVED_SHA256
```

The verifier compares an independently approved contract to a trusted
captured JSON object. An absent leaf is an absent member of an *existing*
object. It never equates an unavailable/wrong-type parent or missing
array element with absent. Explicit null, object presence and exact
literal string are distinct states. It rejects duplicate keys/paths,
bounded input violations and ambiguous paths. The report omits paths
and values (check ordinals and state labels only).
This is not a schema validator, request sender or proof of complete
capture; only explicitly selected states are verified. Status 0 means
all selected states match, 1 mismatch, 2 malformed/unavailable evidence.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-video-ttl-presence/replay.py
python -S -B -m unittest test_json_field_presence_receipt -v
```

[Native observed output](observed.json).
