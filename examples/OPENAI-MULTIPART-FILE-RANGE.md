# Approve the byte range, not the file object's cursor

OpenAI Python [issue #4579](https://github.com/openai/openai-python/issues/4579)
reports that a binary NamedTemporaryFile is refused directly but accepted
inside a multipart tuple. This independent experiment concentrates on a
different receiver boundary: a successful upload does not prove which
part of a file was sent.

## Try the complete workflow without installing packages

From the repository root, Python 3.10+:

```sh
python -S -B examples/try-multipart-file-range.py
```

The demonstration creates a fictional 27-byte local file and uses the
actual compiler and receiver CLIs. It independently serializes and
parses local MIME messages (no HTTP or SDK), accepting the approved
14-byte suffix and rejecting a wrong slice of the **same** length,
an unexpected full file, duplicate parts, missing parts and wrong
purpose. It rejects out-of-bounds intent and a wrong contract pin
as unavailable. Both source and approved contract stay byte-identical.
[Eight expected CLI verdicts](try-multipart-file-range-observed.json)
are verified in CI. The synthetic receiver is only a local teaching
fixture; the native SDK experiment below captures real SDK wire bodies.

## Actual offline experiment

Using OpenAI 3.76.1 and httpx2 2.18.4, send a fictional 27-byte source to
MockTransport (no hosted API, auth, server, or real account). Open each
stream at offset 7, then observe the parsed request part bytes. Run both
sync and async SDKs, including ordinary handles, named temporary files,
BytesIO, immutable bytes, paths, and an intentionally nonseekable
wrapper.

| Input | Actual transmitted bytes (each sync/async) |
| --- | --- |
| bytes, path | whole 27 |
| plain seekable handle, direct or tuple | whole 27 |
| named temporary wrapper, direct | no request, RuntimeError |
| named temporary wrapper, tuple | whole 27 |
| BytesIO, direct or tuple | whole 27 |
| nonseekable wrapper, direct | no request, RuntimeError |
| nonseekable wrapper, tuple | remaining 20 |

Across 20 actual SDK calls, 16 requests reached the mock receiver. 14
contained the full source and two the suffix. Four were refused before
dispatch. In this pinned transport, a seekable input at offset 7 was
rewound; the nonseekable tuple carried only the remaining bytes. The
mock returned successful responses for every request it received. That
does not make either scope correct for every caller, nor prove remote
storage, retry safety, upload authorization or actual provider behavior.
The helper does not correct or replay a request.

## Compile an independent byte-scope contract

From a trusted ordinary local file, with its independently retained
whole-file SHA-256, specify the byte range explicitly. For example,
if the approved file is 27 bytes and the intended remaining interval
is bytes 7 through 26 (inclusive):

```sh
python -S -B multipart_file_contract.py approved.bin --require-source-sha256 HEX --offset 7 --length 20 --purpose batch > approved.json
```

For the whole file instead, use offset 0 and length 27. The values
are examples, not auto-detected approval or retry instructions. The
compiler streams all source bytes in bounded chunks, simultaneously
computes the selected slice digest and verifies the whole-file pin,
stability and explicit range; it creates no file itself. Redirect
only to a **new** contract path; retain its independent SHA-256. The
result is the existing `handoffcut.multipart-fields.v1` contract,
with the purpose digest and selected file-part digest. It contains
no raw payload bytes. No HTTP or file changes are performed. The
contract describes the bytes expected, not the file's provenance or
the cursor during any later transmission. It assumes trusted ordinary
local files, never an adversarial filesystem. It permits an explicitly
empty byte range; provider compatibility is a separate check.

Capture the parsed multipart fields and file digest from an independent
receiver, with actual observation coverage. Compare using the existing
receiver:

```sh
python -S -B multipart_field_receipt.py approved.json captured.json --require-contract-sha256 CONTRACT_HEX
```

Captured format: `{"fields":{"purpose":["batch"]},"files":{"file":["FILE_SHA256"]}}`.
A missing or unavailable receiver capture is not accepted as a success.
Do not invent a capture from the original input or provider status.
Exit 0 matches the selected field occurrences; 1 differs; 2 invalid
or unavailable. Compiler invalid source or bounds exits 2.

## Reproduce

```sh
python -m pip install openai==3.76.1 httpx2==2.18.4
python -B examples/openai-multipart-seek-replay.py
python -S -B -m unittest test_multipart_file_contract -v
```

The native replay independently compiles both approvals and checks
actual multipart content with the existing receiver receipt; 14 whole
matches, two suffix matches, and four no-dispatch cases. The independent
byte equality oracle agrees. [Recorded observations](openai-multipart-seek-observed.json)
contain only fictional fixture digests and outcome summaries. The
dependency-free compiler tests also cover ranges crossing chunk
boundaries, zero-length ranges, incorrect pin, wrong purposes and
payloads, missing file part, and command-line compatibility.

## Prepare the exact small payload before dispatch

For an explicitly approved ordinary local file no larger than 8 MiB,
`multipart_file_snapshot.prepare` returns an immutable multipart tuple
with a literal payload range, explicit plain ASCII filename, and media
type. It independently verifies the whole-file digest and selected range
from one bounded read. It does not upload, write, reopen or modify a file.
The returned bytes are independent of stream cursor behavior and later
source replacement. Do not use the snapshot if a new approval is required.
Large files, unsupported types and mismatched digests are refused; this is
not a streaming or concurrent-path safety guarantee.

```python
from multipart_file_snapshot import prepare
file_tuple = prepare(
    approved_path, approved_sha256, 7, 9,
    "case.jsonl", "application/jsonl",
)
# Pass file_tuple to the explicitly authorized caller, if appropriate.
# Independently compare the actual receiver capture with the range receipt.
```

Actual pinned OpenAI Python / httpx2 MockTransport replay validates sync
and async for five fictional scopes: whole, suffix, interior, empty and
source changed after snapshot. All ten actual requests carry the exact
intended bytes, explicit name and media type, with receiver receipt
agreement. No provider call is made; the mock accepting empty files is
not evidence that a hosted endpoint accepts them.
[Native results](openai-multipart-snapshot-observed.json).
