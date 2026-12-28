# Resumable upload: final result, causal error, and bytes received

[python-genai issue #3605](https://github.com/googleapis/python-genai/issues/3605)
reports that a missing upload-status header on a 503 can lead to later
400 responses masking the original failure. The following experiment
runs the actual public `files.upload` and `aio.files.upload` entry
points in google-genai 3.12.0 / HTTPX2 2.18.2 against entirely fictional
in-process transports. The chunk size is reduced to three bytes and
sleeps are replaced with no-ops; upload logic is otherwise unchanged.

```sh
python -m pip install google-genai==3.12.0 httpx2==2.18.2 google-auth==2.63.7 pydantic==2.14.4
python -B examples/genai-upload-attempt-replay.py
```

14 native calls, seven scenarios each in sync and async HTTPX2. The two
paths agreed. No provider requests, tokens, credentials, uploaded user
files or inference. This does not test the aiohttp branch.

| Mock observation | SDK outcome | Receiver bytes / 6 |
| --- | --- | ---: |
| 200 active, 200 final | Success | 6 |
| 503 no header, 400, 400 | ClientError 400 | 0 |
| 503 active, rolled back, 200 final | Success | 3 |
| 503 active, committed, 200 final | Success | 6 |
| 503 no header, 200 active, 200 final | Success | 6 |
| 400 no header three times | ClientError 400 | 0 |
| 200 active, 503 final | ServerError 503 | 3 |

The two 503-active scenarios have **identical request/response traces**
and both return success, yet the independent fictional receiver ledger
differs. This is a controlled demonstration that an attempt log alone
cannot establish received bytes, not a claim that Google's real server
returns a successful final response for incomplete uploads. The fixture
is intentionally permissive to make that missing evidence observable.

Keep the first error and later errors separately for diagnosis; do
not infer the initial failure from the last exception. Obtain independent
receiver coverage or a trusted complete-object hash where available.
The receiver ledger in this experiment is synthesized at the receiving
boundary, not inferred from client request offsets. No retry policy
or safe resumability claim follows from these mock scenarios.

[Machine-readable observations](genai-upload-attempt-observed.json).
This is independent research related to an existing issue, not a new
upstream fix, submitted PR, or claim of actual service behavior.
