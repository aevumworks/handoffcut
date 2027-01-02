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
