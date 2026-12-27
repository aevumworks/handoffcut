# SDK-observed completion and wire-delimited termination are different evidence

The [WHATWG event stream interpretation](https://html.spec.whatwg.org/multipage/server-sent-events.html#event-stream-interpretation)
requires the blank line to dispatch a pending event, and discards it at
EOF if that delimiter is absent. The [pinned OpenAI Node implementation](https://github.com/openai/openai-node/blob/2b61b4775a806a17e69bd8787d2b389454a5cfeb/src/core/streaming.ts#L688-L704)
intentionally tolerates a missing final blank line after clean EOF;
its [official regression test](https://github.com/openai/openai-node/blob/2b61b4775a806a17e69bd8787d2b389454a5cfeb/tests/lib/streaming-core.test.ts#L489-L502)
expects the final completion to be visible. The
[pinned Python decoder source](https://github.com/openai/openai-python/blob/3a57f86f42cc930a5320e1e7c845327a872823ec/src/openai/_streaming.py#L432-L521)
has a different dispatch boundary. This is a known compatibility choice,
not an upstream bug or evidence of a live service defect.

## Reproduce actual published SDK decoders offline

From a fresh source checkout, install the exact SDK releases in an isolated
environment; then run:

```sh
npm install --no-save --ignore-scripts --no-audit --no-fund openai@7.82.1
python -m pip install openai==3.74.0
python -B examples/sse-clean-eof-replay.py
```

The native Node iterator and Python synchronous/asynchronous SSE
decoders receive the same six invented ASCII event streams entirely
in memory. No HTTP session, credentials, model or real provider call is
made. The last JSON object is syntactically valid in every
terminal-containing fixture. For each stream, the replay uses one
chunk, every possible two-chunk boundary (including between CR and LF),
and individual byte chunks. The independent authored wire-delimiter
labels are retained separately from the SDK-observed event types.
The [actual recorded result](sse-clean-eof-observed.json) shows:

| Fixture | Wire-delimited terminal? | Node observed terminal? | Python sync / async terminal? | Error observed? |
| --- | --- | --- | --- | --- |
| LF blank line | yes | yes | yes / yes | no |
| CRLF blank line | yes | yes | yes / yes | no |
| One LF before clean EOF | no | yes | no / no | no |
| No LF before clean EOF | no | yes | no / no | no |
| Heartbeat only | no | no | no / no | no |
| No LF, interrupted read | no | no | no / no | yes, all three |

All **869 chunk partitions per decoder** (2,607 total) produced one
consistent result per fixture. The interrupted read was explicitly
injected after the last supplied chunk; it was not treated as a clean
EOF by any decoder. The observed application-visible terminal is not
a statement about the provider's effect, success or persistence.
If only the consumer export is available, report wire completeness as
unknown rather than inferring it from terminal presence or absence.
This replay measures decoder-level events, not public request
helpers, network proxies or model performance.
