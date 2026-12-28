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

## Use the independent receipt (no SDK needed)

```sh
python -S -B examples/try-upload-delivery.py
python -S -B upload_delivery_receipt.py approved.json observed.json --require-contract-sha256 HEX
```

The approved contract is exactly `{"session":"fixture","size":6,"sha256":"..."}`.
The session is a stable opaque local identifier, **never** the credentialed
upload URL. Size is a nonnegative byte count and sha256 is the exact
approved object's SHA-256. Pin the contract before the upload.

The observed JSON contains the same session, trace_complete (boolean),
attempts (ordered upload/finalize command, offset, size, HTTP status,
upload_status string or null), outcome (success/error/unknown),
reported_error (HTTP error number or null), and receiver (null if not
available). Example: [trial fixture](try-upload-delivery.py).

Receiver evidence must independently describe the same session:
coverage_complete (whether all stored ranges were enumerated), finalized
(boolean), ranges (nonoverlapping [offset,length] pairs), and
object_sha256 (independently computed over the complete assembled object,
or null when unavailable). Unknown coverage or digest cannot pass;
overlap/malformed evidence is refused. Equal bytes without receiver
finalization do not pass. The receipt also preserves first and last HTTP
error status separately from the reported error, without claiming the
first error was causally responsible.

Exit 0 means the declared narrow receipt matches, 1 means mismatch or
unqualified evidence, 2 means unavailable/malformed or wrong pin.
An accepted final response is **not** a substitute for independently
observed receiver bytes. No retry, resumption, provider calls, trust
authentication, or verification of capture completeness is performed.
Some provider APIs cannot produce this independent evidence, which
must remain unknown rather than be reconstructed from the uploader.

The original 14 actual SDK calls are rerun with receiver-side spans and
whole-object digests, giving three accepted and four rejected scenarios
per path. The no-install demo covers 13 controls, with 2,048 independent
byte-set checks covering every eight-byte coverage pattern and evidence
state.

## Follow-up: actual aiohttp over loopback

The previously untested aiohttp branch was run with aiohttp 3.14.5 and
the same SDK 3.12.0 against a real isolated `127.0.0.1` HTTP server.
The explicit aiohttp session has environment proxy routing disabled.
The SDK's HTTPX request path is refused in the fixture, and the native
branch selection is asserted. The server reads actual request bodies
and independently records received bytes and finalization. The seven
cases exactly agree with both previous HTTPX2 paths, including three
matching and four rejecting receipt results.

```sh
python -m pip install aiohttp==3.14.5
python -B examples/genai-upload-aiohttp-replay.py
```

[Native loopback observations](genai-upload-aiohttp-observed.json).
No provider connection or real credentials. Server semantics are
fictional and deliberately permissive; this still is not evidence of
incomplete successful uploads on Google's production service.
