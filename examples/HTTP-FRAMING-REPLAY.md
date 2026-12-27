# A clean reader return and a delimited terminal are independent of HTTP framing

[RFC 9112](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.3)
distinguishes explicit length/chunk boundaries from connection-close
delimitation. This closed loopback HTTP/1.1 experiment is intentionally
not an SDK mock, real provider, remote action or model inference. It uses
actual Python 3.12 http.client sized reads and HTTPX 0.28.1 raw iteration.
Every fixture emits HTTP 200. A separate raw socket request to each
deterministically authored case checks the actual wire response; its
chunk end evidence is not attached to either client's distinct request.

```sh
python -m pip install httpx==0.28.1
python -B examples/http-framing-replay.py
```

[Observed native results](http-framing-observed.json):

| Case | HTTPX drain | Sized stdlib drain | Actual authored/observed framing |
| --- | --- | --- | --- |
| Complete length + terminal | clean, terminal | clean, terminal | length matches |
| Short length + terminal | protocol error, terminal seen | clean, terminal seen | declared length exceeds body |
| Complete chunks + terminal | clean, terminal | clean, terminal | zero chunk observed separately |
| Missing final zero chunk | protocol error, terminal seen | incomplete read | no terminal chunk |
| Close-delimited delta | clean, no terminal | clean, no terminal | close boundary only |
| Complete length but delta-only | clean, no terminal | clean, no terminal | length matches |
| Complete length, undelimited SSE terminal | clean, no delimited terminal | clean, no delimited terminal | length matches |

Stopping HTTPX iteration immediately at the delimited terminal in the
missing-zero case suppresses the later observed read error; that is
**stopped early**, not successful drainage. The fixture checks the exact
authored LF-delimited marker, not a general SSE parser.

The dependency-free receipt accepts caller-provided same-request
evidence, without taking network actions:

```json
{"status":200,"framing":"length","declared_length":64,"received_bytes":64,
 "read_state":"drained","chunk_end_observed":null,"terminal_delimited":true}
```

```sh
python -S -B examples/http-framing-receipt.py evidence.json
```

A drained matching length can establish the scoped framing evidence;
for chunked transport, raw chunk-end observation must be supplied
independently for that same request. Client drain alone is not treated
as independent wire evidence. Close-delimited and early-stop cases can
remain unknown. A read error, declared length mismatch at drainage, or
observed missing chunk end is negative evidence. Exit 0 requires success
status, drainage, affirmative framing and application terminal; 1 means
that combined evidence is not confirmed; 2 means invalid/unavailable.
No model/provider completion, persistence, effect or retry authorization
is asserted. This is a bounded observation receipt, not an HTTP parser.
