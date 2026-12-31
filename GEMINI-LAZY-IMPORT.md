# Async import receipt: warm success does not imply warm failure

A local diagnostic for Google Gen AI 3.12.0. It observes the actual lazy-import resolver during four mocked `voices.list()` operations: first success, repeat success, first HTTP 400, repeat HTTP 400. Both sync and async transports use in-process mocks (no service, account, or live request). The second isolated process accesses the public `client.aio.voices` property before entering the loop.

| Condition | First success: on-loop resolver calls / cache misses | Repeat success | First 400 | Repeat 400 |
|---|---:|---:|---:|---:|
| Cold | 358 / 6 | 27 / 0 | 26 / 1 | 26 / 0 |
| Public property accessed before loop | 27 / 2 | 27 / 0 | 26 / 1 | 26 / 0 |

A cache miss means the module name was absent from `sys.modules` immediately before the resolver call; a cache hit is not proof of blocking disk I/O. This diagnostic counts requests for modules, not measured delay or the complete import machinery. The captures are specific to Python 3.12 and these synthetic responses.

The public accessor reduced initial resolver activity but did not preload the first error path. This is a useful distinction when reviewing any async SDK's initialization contract. Motivated by [googleapis/python-genai #3634](https://github.com/googleapis/python-genai/issues/3634); no upstream changes or workaround are asserted.

```sh
python -S -B -m unittest test_lazy_import_receipt
python -m pip install google-genai==3.12.0 httpx2==2.18.4 pydantic==2.14.4
python -B gemini_lazy_import_replay.py
python -B gemini_lazy_import_replay.py --preaccess
```

The first command independently checks captured evidence without vendor dependencies. Each of the other commands should start a fresh process; running both in one interpreter destroys the cold comparison. The instrumentation uses a private resolver strictly for local diagnostics, not a supported production integration.

A clean environment containing only the SDK-declared HTTPX2 transport (no legacy HTTPX) reproduced both pinned captures byte for byte. The diagnostic now explicitly uses HTTPX2; the original HTTPX-based captures are identical.
