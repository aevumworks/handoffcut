# Bounded disk-backed upload input staging

OpenAI Python [issue 4588](https://github.com/openai/openai-python/issues/4588)
reports that passing a Path reads its full contents into memory. We
verified this with the real OpenAI 3.76.1 and httpx2 2.18.4 SDK stack,
using a local custom transport that consumes multipart chunks into a
temporary disk file, independently checks MIME headers, exact byte count
and SHA-256, and returns a fictional response. No API request or socket.

At 4, 16 and 32 MiB, all nine locally captured multipart requests
delivered the exact expected bytes. Python tracemalloc peaks were at
least the entire payload for Path input, but below 2 MiB for an open
file and for the staged variant. In one Linux run at 32 MiB, peaks were
33,711,925, 162,733 and 234,478 bytes respectively. These are local
Python allocation observations, **not** process RSS, bandwidth or API
limits, and may differ on another run.

An open file already avoids whole-payload memory allocation, but it
does not freeze the selected source against subsequent replacement or
edits. The existing small in-memory snapshot is useful for small
ranges. This alternative stages approved bytes to a private temporary
directory, checks the **full source SHA-256**, and yields a read-only
file descriptor at offset zero. It uses 64 KiB reads and a 512 MiB
source limit; the selected range consumes temporary disk space.

```python
from multipart_file_stage import stage

with stage(path, approved_sha256, offset, length, "data.jsonl",
           "application/jsonl") as file_tuple:
    # Pass file_tuple to the caller's existing SDK, while context is open.
    # No request is made by stage().
    ...
```

No overwrite or external send occurs. It verifies a known full-source
digest and explicit byte range, not filename semantics, JSON contents,
remote retention or authorization. The source remains unchanged.
Caller must keep the context open through all reads and retain control
of the request; handle closes and staging is cleaned on exit, including
on exceptions. This does not defend against a hostile local process
with access to the same private temporary directory. The separate
receiver receipt remains necessary.

Reproduce locally with pinned SDKs:

```sh
python -B examples/openai-multipart-disk-stage-replay.py
```

The committed observed JSON holds stable coarse classifications;
local-peaks JSON records the actual example allocation peaks.

## Retry identity, including async callers

`python -B examples/openai-multipart-disk-stage-retry.py` performs 12
actual SDK calls (six synchronous, six asynchronous), with two wire
attempts each against a fictional transport that first returns HTTP
503, then returns success. The source is changed in place to different,
same-length synthetic bytes either before the first send or between
attempts. The independently counted receiver checks exact multipart
length, headers and SHA-256; it intentionally returns a successful
fictional response even for wrong content to isolate the sender.

- Direct open-file whole-source control: 6 of 8 wire attempts had the
  wrong approved payload, despite a normal final response.
- Disk-stage: 16 of 16 wire attempts matched, including an 8 MiB whole
  source and a 4 MiB + 7 byte range beginning three bytes before a 64 KiB
  boundary. Both source-change timings were tested.

This is identity evidence for the pinned local HTTP stack, **not** an
authorization to retry a real upload, a remote idempotency proof, or a
promise of nonblocking disk I/O on async event loops. The actual client
is responsible for retry policy and effect reconciliation.
