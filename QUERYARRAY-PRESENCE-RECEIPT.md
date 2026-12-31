# Empty array versus one empty string in SDK serialization

[OpenAI Python #4600](https://github.com/openai/openai-python/issues/4600)
describes ambiguous comma-array serialization. A contributor already has
a proposed fix; this independent experiment does not submit another patch.

We ran actual OpenAI Python 3.77.0 Querystring serialization on 11 invented
arrays, four formats, and a separate unchanged key. Of 44 native calls,
three comma-mode cases (empty array, one null, two nulls) serialised to a
present key with an empty value. All other 41 presence checks matched,
including a real one-item array containing an empty string.

The Python-only receipt compares presence and declared key form for one
approved array. It does not claim complete array value equality, delimiters,
server interpretation, transport or API behavior. Only the selected key
family is checked. No request, SDK client or credential is used.

Plan: {"name":"a","format":"comma","values":[]}
Query artifact: the raw encoded query string, without URL or trailing line.

```sh
python -S -B queryarray_presence_receipt.py plan.json query.txt --require-plan-sha256 APPROVED_SHA256
python -S -B -m unittest test_queryarray_presence_receipt
# Native replay, if openai==3.77.0 is installed separately:
python -B queryarray_replay.py
```

Exit 0: approved presence and key form match; 1: discrepancy; 2: unavailable.

## Encode a local approved array with an explicit ambiguity check

The optional stdlib-only codec takes exactly the same approved plan:
it emits only that array (not a URL or HTTP request), drops nulls while
preserving original indices for the indices format, preserves explicit
empty strings, and rejects a comma-bearing element in the comma format
rather than silently joining ambiguous elements.

```sh
python -S -B queryarray_codec.py plan.json --require-plan-sha256 APPROVED_SHA256 > query.txt
python -S -B queryarray_codec.py plan.json --require-plan-sha256 APPROVED_SHA256 --verify query.txt
```

The encoder emits no trailing newline. The verifier compares the full
ordered list of decoded key/value strings, including duplicate keys and
original indices; unrelated fields fail because this is a single-array
contract. JSON primitive types intentionally become strings. It does
not assume that a particular server decodes arrays in the same way.

Native offline comparison: 1,600 actual SDK serializer calls from all
arrays of length 0–3 over seven invented values and four formats.
141 comma-format inputs contain a comma-bearing element, so the codec
refuses them. Of the remaining 1,459 cases, 1,455 native results match
the declared decoded-pair contract (four absent/all-null comma arrays
differ); the codec matches all 1,459. This is bounded fixture coverage,
not a general SDK replacement or a service compatibility claim.

## Review an entire ordered query artifact

A real producer may emit several arrays and ordinary scalars at once.
The new receiver accepts an explicit complete ordered field roster with
unique simple names, preserves empty strings and original array indices,
and distinguishes a field discrepancy from cross-field order alone.
It refuses ambiguous comma elements, invalid percent escapes and unknown
fields rather than assuming a particular server interpretation.

Plan example:

```json
{"fields":[{"name":"a","format":"comma","values":[]},{"name":"marker","value":"ok"},{"name":"b","format":"repeat","values":["","x"]}]}
```

```sh
python -S -B query_roster_receipt.py plan.json query.txt --plan-sha256 APPROVED_SHA256
python -S -B -m unittest test_query_roster_receipt
```

The verifier reports counts and field positions, not values; it checks the
complete decoded pair order, not lexical percent-encoding equivalence.
Unknown fields and unexpected key forms fail. No URL/network operation
is performed.

Two actual SDK versions (3.76.1 and 3.77.0), four formats and 36 pairs of
invented arrays per format with an unchanged scalar marker give 144
cases per version. 124 match; the 20 comma cases with at least one empty
or all-null array do not. Both fields are independently identified.
Native replay prints the complete synthetic result or a deterministic
summary with the full ordered report hash using `--summary`.
