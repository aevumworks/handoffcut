# Worker failure metadata can survive without transporting the exception

This follows the [SDK exception serialization replay](PYTHON-SDK-EXCEPTION-HANDOFF.md) and the independently reported [process pool failure in issue #2629](https://github.com/openai/openai-python/issues/2629#issuecomment-8002174136).

On Linux with Python 3.12.16, OpenAI Python 3.76.1 and httpx2 2.18.2,
we used an actual `ProcessPoolExecutor` with one worker and an explicit
`spawn` context. Three kinds of exception were constructed locally,
without API calls. Each was tested in a fresh pool, either raised
through the future or caught in the worker and returned as an explicit
failed-job record. After each outcome we submitted a second independent
marker job to that same pool. Two actual executions produced identical
result lines.

| Synthetic failure | Direct future result | Following job | Explicit record approach | Following job |
|---|---|---|---|---|
| Plain OpenAIError | OpenAIError | completed | failed record | completed |
| RateLimitError (429) | BrokenProcessPool | BrokenProcessPool | failed record with 429/code/request ID | completed |
| APITimeoutError | BrokenProcessPool | BrokenProcessPool | failed record with class name | completed |

The result illustrates a concrete workflow boundary: preserving the
failure information and continuing the pool need not require transferring
the entire exception object. But callers of a record-based interface must
check the explicit failure status; treating a returned future as success
would be a different bug. This is a deliberately narrow application
pattern, not a fix for the SDK or general recovery/retry strategy.

No credentials, real request identifiers, raw bodies, traceback, request
or response objects are transferred by the record. Tests use only
invented data and do not make requests, retry a job, or reconstruct an
exception. Production applications must decide what metadata is safe to
retain. No Ray, Windows, or other runtime result is claimed.

## Reproduce

Use an isolated Python environment with `openai==3.76.1` and
`httpx2==2.18.2`. Save as `pool_replay.py` and run as a file
(not from a notebook cell) so spawn can import the worker functions.

```python
"""Test actual Python process-pool failure handoffs using invented SDK errors."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import sys
from importlib.metadata import version

import httpx2
import openai


def work(kind, record):
    request = httpx2.Request("GET", "https://example.invalid/fixture")
    if kind == "plain":
        error = openai.OpenAIError("synthetic")
    elif kind == "timeout":
        error = openai.APITimeoutError(request)
    elif kind == "429":
        response = httpx2.Response(429, request=request, headers={"x-request-id": "fixture-id"})
        error = openai.RateLimitError("synthetic", response=response, body={"code": "fixture-limit"})
    else:
        raise ValueError("invalid fixture")
    try:
        raise error
    except openai.OpenAIError as exc:
        if not record:
            raise
        # A failed job remains failed; no retry, re-raising or full exception copying.
        return {
            "outcome": "failed",
            "type": type(exc).__name__,
            "status": getattr(exc, "status_code", None),
            "code": getattr(exc, "code", None),
            "request_id": getattr(exc, "request_id", None),
        }


def next_job():
    return "next-job-completed"


def main():
    print(json.dumps({"python": sys.version.split()[0], "openai": version("openai"),
                      "httpx2": version("httpx2"), "start": "spawn"}))
    for kind in ("plain", "429", "timeout"):
        for record in (False, True):
            with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn")) as pool:
                failure_type = None
                received = None
                try:
                    received = pool.submit(work, kind, record).result(timeout=20)
                except Exception as e:
                    failure_type = type(e).__name__
                try:
                    subsequent = pool.submit(next_job).result(timeout=20)
                except Exception as e:
                    subsequent = type(e).__name__
                assert failure_type != "TimeoutError" and subsequent != "TimeoutError"
                if record:
                    assert received["outcome"] == "failed" and subsequent == "next-job-completed"
                print(json.dumps({"fixture": kind, "explicit_record": record,
                                  "parent_exception": failure_type, "parent_record": received,
                                  "subsequent": subsequent}))


if __name__ == "__main__":
    main()
```
