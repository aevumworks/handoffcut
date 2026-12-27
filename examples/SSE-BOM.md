# A terminal event can survive while a text delta is silently lost

This offline companion to [the clean-EOF replay](SSE-CLEAN-EOF.md) tests
complete JSON payloads, not only event type names. It uses published
OpenAI Node 7.82.1 and Python 3.74.0 decoder implementations and nine
authored UTF-8 streams. No provider request or credentials are involved.

A stream begins with a delta containing Chinese characters, an emoji and a
literal U+FEFF **inside** its JSON string, then a completed event.
The [HTML event-stream parsing reference](https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream)
removes one initial BOM, not a BOM on an arbitrary subsequent field.
The expectations here apply that framing rule to the authored fixtures,
not to a promise of SDK conformance.

| Wire variant | Partitions per decoder | Node payload matches expected | Python sync/async matches expected |
| --- | ---: | --- | --- |
| LF, Unicode | 167 | 167/167 | 167/167 each |
| CR only | 167 | 167/167 | 167/167 each |
| CRLF then LF | 169 | 169/169 | 169/169 each |
| LF then CRLF | 169 | 169/169 | 169/169 each |
| One leading BOM | 170 | 170/170 | 0/170 each |
| Two leading BOMs | 173 | 173/173 | 173/173 each |
| BOM after heartbeat | 183 | 0/183 | 183/183 each |
| Multiple data lines | 174 | 174/174 | 174/174 each |
| Comment before dispatch | 179 | 179/179 | 179/179 each |

For a leading BOM, Python emits only completion, losing the delta without
an error; Node emits both exact payloads. A BOM after a heartbeat is
different: the reference treats the BOM-prefixed field name as unknown.
Node nevertheless emits the delta; Python skips it. Both keep the terminal
in every case, including the disagreements. The literal in-payload U+FEFF
is retained whenever that delta is emitted. Two leading BOMs are an
intentional negative control: stripping exactly one leaves the first
field unknown.

The partition set covers whole-body input, every possible single byte
split, and byte-at-a-time input, not all arbitrary partitions.
Each decoder processes 1,551 layouts (4,653 total).
The [frozen report](sse-bom-observed.json) includes the full synthetic
decoded objects, counts, fixture hashes and expected payloads.

Use a disposable checkout and isolated Python environment:

```sh
npm install --no-save --ignore-scripts --no-audit --no-fund openai@7.82.1
python -m pip install openai==3.74.0
python -B examples/sse-bom-replay.py > observed.json
python -c 'import json; assert json.load(open("observed.json", encoding="utf-8")) == json.load(open("examples/sse-bom-observed.json", encoding="utf-8"))'
```

This is version-specific, low-level decoder evidence. It does not test
live provider traffic, high-level SDK helpers, or claim the tested SDKs
promise browser EventSource semantics. A completion marker by itself is
not proof that all preceding content was retained. Compare the expected
payload or independently bound sequence evidence at the receiving side.
