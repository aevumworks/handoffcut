# Keep TLS trust loading off the async WebSocket event loop

[OpenAI Python issue #4507](https://github.com/openai/openai-python/issues/4507)
reports blocking certificate loading when the async Live and Realtime
connection paths create their default TLS contexts.

Six actual SDK 3.76.1 / websockets 17.4 connections to a local TLS WebSocket
server use a freshly created, trusted test certificate. The native
SSLContext trust-loading calls are observed, and the actual negotiated
SSL object's verification mode, hostname-check setting and peer certificate
are checked. A dummy fixture key never leaves loopback.

| Connection mode | Realtime trust loads on loop | Live trust loads on loop |
| --- | ---: | ---: |
| Default | 1 | 1 |
| Context created before loop | 0 | 0 |
| Context created in worker | 0 | 0 |

Both explicit context paths use CERT_REQUIRED and hostname checking.
Both APIs reject an untrusted test certificate and a trusted certificate
with the wrong hostname. The worker mode observes one trust load off the
event loop per connection. No model, external network service, paid API,
TLS bypass or production latency measurement is involved.

`tls_setup_receipt.review(events, expected_clients)` requires the explicit
count, verified certificate/hostname connection observations, and absence
of trust loading on the event loop under that policy. This receipt depends
on truthful instrumented observation, not the connection's mere success.
It does not certify all other I/O or prove application latency.

```sh
python -m pip install openai==3.76.1 websockets==17.4
python examples/openai-tls-setup-replay.py
python -m unittest test_tls_setup_receipt -v
```

Requires local OpenSSL CLI to generate an ephemeral loopback certificate.
See [normalized native observations](openai-tls-setup-observed.json).
This is a separate calibration of an existing upstream issue, not a
submitted SDK fix. For real deployments retain the intended CA trust and
hostname verification policy; do not disable verification to avoid setup cost.
