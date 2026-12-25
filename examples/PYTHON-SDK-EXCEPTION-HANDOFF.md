# Python SDK: exception transport versus explicit failure metadata

Offline replay motivated by [openai-python issue #2629](https://github.com/openai/openai-python/issues/2629), which describes exception serialization in Ray. This experiment uses locally constructed SDK exceptions, not Ray or a real OpenAI request.

On Python 3.12.16 with published `openai==3.76.1` and `httpx2==2.18.2`, two executions produced identical results. Plain `OpenAIError` round-tripped under both pickle protocols; the other eleven fixture classes did not.

| Locally created exception | Pickle protocol 4 | Protocol 5 |
|---|---|---|
| OpenAIError | selected fields match | selected fields match |
| APIError | TypeError | TypeError |
| APIConnectionError | TypeError | TypeError |
| APITimeoutError | AttributeError | AttributeError |
| 400, 401, 403, 404, 409, 422, 429 and 500 SDK status errors | TypeError | TypeError |

A separate four-field JSON projection (exception class name, status, code, request identifier) preserved those fields on all 12 fixtures. This is deliberately a lossy metadata record, not serialization or restoration of the exception itself. It does not carry the message, raw body, full request, response, headers, traceback, retry instructions or actual task outcome. Request identifiers and error codes may themselves be sensitive; the demo uses only invented constants. A real application should decide what is appropriate to log and retain.

The fixture compares only four selected fields; it is not a test of full object equivalence, a claim that every SDK exception fails, or a solution to Ray transport. It neither performs retries nor infers retryability from a status. Never deserialize untrusted pickle data.

## Reproduce

In an isolated environment install `openai==3.76.1` and `httpx2==2.18.2`, then save and run the script below. The program never connects to a network endpoint and unpickles only its own local synthetic objects.

```python
"""Offline exception handoff replay using only locally constructed fixtures."""
import json
import pickle
import sys
from importlib.metadata import version

import httpx2
import openai


def snapshot(error):
    # Deliberately do not transfer request, response, raw body or traceback.
    return {
        "type": type(error).__name__,
        "status": getattr(error, "status_code", None),
        "code": getattr(error, "code", None),
        "request_id": getattr(error, "request_id", None),
    }


def fixtures():
    request = httpx2.Request("GET", "https://example.invalid/test")
    yield openai.OpenAIError("synthetic")
    yield openai.APIError("synthetic", request, body={"code": "fixture"})
    yield openai.APIConnectionError(request=request)
    yield openai.APITimeoutError(request)
    for status, kind in [
        (400, openai.BadRequestError), (401, openai.AuthenticationError),
        (403, openai.PermissionDeniedError), (404, openai.NotFoundError),
        (409, openai.ConflictError), (422, openai.UnprocessableEntityError),
        (429, openai.RateLimitError), (500, openai.InternalServerError),
    ]:
        response = httpx2.Response(status, request=request, headers={"x-request-id": "fixture-id"})
        yield kind("synthetic", response=response, body={"code": "fixture"})


def main():
    print(json.dumps({"python": sys.version.split()[0], "openai": version("openai"),
                      "httpx2": version("httpx2")}))
    for error in fixtures():
        before = snapshot(error)
        outcomes = {}
        for protocol in (4, 5):
            # Only the bytes created in this same process are ever unpickled.
            try:
                restored = pickle.loads(pickle.dumps(error, protocol=protocol))
                outcomes[str(protocol)] = ("matches" if snapshot(restored) == before
                                           else "metadata_differs")
            except Exception as exc:
                outcomes[str(protocol)] = type(exc).__name__
        transferred = json.loads(json.dumps(before))
        assert transferred == before
        print(json.dumps({"fixture": before, "pickle_roundtrip": outcomes,
                          "explicit_json_fields_match": transferred == before}))


if __name__ == "__main__":
    main()
```
