# Verify the actual Gemini public HTTP request boundary, not just the helper

[The earlier private transformer reproduction](GEMINI-CONTENT-BOUNDARY.md) concerns [python-genai #3613](https://github.com/googleapis/python-genai/issues/3613). A separate offline mock-transport experiment checks the public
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

## Async and streaming boundaries

The same independent expected full rosters were applied to actual public
`client.aio.models.generate_content` and
`client.aio.models.generate_content_stream` requests. The streaming response
is a local synthetic SSE event; no model or network is involved. The
synchronous mock transport rejects any accidental synchronous call.

Across both SDK versions, each asynchronous route was tested with eight
fictional sequences and four preparation modes (128 total mock requests).
For each of the two async methods, the direct raw, explicit typed, and
adapter-before-helper preparation paths all matched 16/16; the raw private
helper path mismatched 16/16. The async public route therefore also preserves
the tested boundaries without requiring private preprocessing.

```sh
python -B gemini_content_async_wire_replay.py
```

[3.11.1 async wire captures](gemini-content-async-wire-3111.json) ·
[3.12.0 async wire captures](gemini-content-async-wire-3120.json).
Only complete request boundaries are evaluated here, not partial function
argument execution, actual remote streaming latency, or model responses.
