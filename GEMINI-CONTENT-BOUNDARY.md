# Preserve full-turn boundaries in mixed Gemini content

[python-genai #3613](https://github.com/googleapis/python-genai/issues/3613)
reports a full Content dictionary being moved ahead of accumulated parts.
Actual SDK 3.11.1 and 3.12.0 offline transformations were tested with all
18 combinations of text/function-call/function-response before and after
an explicit user/model turn. All 36 unadapted results changed the intended
turn ordering or grouping. All 36 adapter and typed-object controls matched
the independent ordered role/part roster. The adjacent loose-text grouping
control also passed. No model client, API request, key, network inference,
or real conversation data was involved.

For a mixed list with an explicitly identified full turn, convert it through
the SDK public Content validator before giving it to your existing workflow:

```python
from gemini_content_boundary import adapt
contents = adapt(["first", {"role":"model","parts":[{"text":"middle"}]}, "last"])
```

The adapter only accepts complete role/parts dictionaries with user/model
role and nonempty parts; other SDK objects and ordinary part dictionaries
are passed through. It is not an arbitrary schema parser or all-modality
normalizer and does not validate permissions or model execution.

The independent receiver accepts an approved JSON list of
`{"role":"user","parts":[{"text":"first"}]}`-style turn objects and an actual
serialized list in the same shape. It checks whole payloads, member types,
turn order and part boundaries, not merely flattened text. Source hash
must match the independently approved roster.

```sh
python -S -B gemini_content_boundary.py approved.json APPROVED_SHA256 actual.json
python -S -B -m unittest test_gemini_content_boundary
python -B gemini_content_boundary_native.py
```

The last command requires the SDK; it calls its local internal transformer
only to reproduce the reported behavior, not as part of the public adapter.
The actual capture files record the 18 comparisons for each tested version.

## No-install replay of the original full payloads

[Download the small trial ZIP](examples/gemini-content-trial/gemini-content-trial.zip),
extract it to a new directory, and run:

```sh
python -S -B gemini_content_trial.py
```

This replays 36 full native and 36 adapted turn rosters captured during
the two actual SDK tests, including function-call/function-response payloads.
It needs no installed SDK, API, credentials or internet once downloaded.
It is a replay of recorded native results, not a new SDK invocation.
The approved rosters in the fixture were independently constructed before
conversion; for your own actual delivery supply your own approved SHA-pinned
roster. `gemini_content_boundary_capture.py` regenerates complete captures
with the respective SDK installed locally.

## Verify the actual public HTTP request boundary, not just the helper

A separate offline mock-transport experiment checks the public
`client.models.generate_content` request body. The same raw mixed input
can be handled correctly by public SDK validation even though explicitly
preprocessing it with the private transformer produces the wrong turn
order. In each of eight invented turn sequences, compare an independently
specified full wire roster (including camelCase function-call payloads) to
four real SDK request serializations:

| Route | SDK 3.11.1 | SDK 3.12.0 |
| --- | ---: | ---: |
| Explicit typed adapter + public generate | 8/8 correct | 8/8 |
| Original mixed list directly to public generate | 8/8 | 8/8 |
| Private helper on mixed list, then public generate | 0/8 | 0/8 |
| Adapter before private helper, then public generate | 8/8 | 8/8 |

Actual 64 mock HTTP bodies captured. Thus the direct public call is a
positive control for this scope; **do not report the private-helper
reproduction as a failure of the public generate_content route**.
The privacy-safe local experiment uses fictional content, dummy key and
both explicit HTTPX mock transports, no external requests, model execution
or real API credentials. Only this bounded set of turn sequences, SDK
versions and public generate route are verified.

```sh
python -B gemini_content_wire_replay.py
```

[3.11.1 wire captures](gemini-content-wire-3111.json) ·
[3.12.0 wire captures](gemini-content-wire-3120.json).
