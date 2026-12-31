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
