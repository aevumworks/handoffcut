# Preserve nested field presence when forwarding SDK observations

An SDK typed attribute may hold the same value when a field was
absent and when the input explicitly supplied null. The
[OpenAI Python SDK documentation](https://github.com/openai/openai-python#how-to-tell-whether-none-means-null-or-missing)
explains how to distinguish these states using field-presence
metadata. A serialization boundary can discard that distinction.

```sh
python -m pip install openai==3.76.1 pydantic==2.14.4
python examples/python-sdk-field-presence.py
```

This is an offline replay with actual SDK ChatCompletionChunk
objects; no client, key, model or HTTP service is used. Two selected
nested optional fields (content and refusal) each vary across
absent, null, empty string and a fictional nonempty string.
All other delta fields are omitted. These are 16 synthetic local
validation inputs, not claims about which combinations a live
provider emits.

Observed with CPython 3.12.16, OpenAI Python SDK 3.76.1 and
Pydantic 2.14.4. Two complete runs gave identical JSON.

| Forwarded observation | Distinct states out of 16 | Exact presence of two selected fields after serialization | Exact full delta presence after revalidation |
|---|---:|---:|---:|
| Typed values | 9 | N/A | N/A |
| model_dump() | 9 | 9 | 0 |
| model_dump(exclude_none=True) | 9 | 9 | 9 |
| model_dump(exclude_unset=True) | 16 | 16 | 16 |
| SDK to_dict() | 16 | 16 | 16 |
| SDK to_json() | 16 | 16 | 16 |

The distinct-state count compares serialized nested delta
observations, not the fixture label. model_dump() adds absent
default fields to the nested delta, so even the nine combinations
whose selected field presence is retained do not preserve the
whole original delta field set. Excluding None loses explicit
nulls. The SDK's presence-aware serialization retains the
information on these examples.

This is a finite observation test, not an SDK bug report.
For replaying or forwarding such events, choose the SDK's
documented presence-preserving representation if downstream
logic needs this distinction. Preserve other required event
identity and ordering information separately; this experiment
does not establish the outbound schema validity, a model's
behavior, or a complete stream-resumption contract.
