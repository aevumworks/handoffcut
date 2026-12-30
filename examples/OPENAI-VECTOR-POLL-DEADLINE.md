# Distinguish a polling wait limit from strict terminal acceptance

[OpenAI Python #4577](https://github.com/openai/openai-python/issues/4577)
requests an opt-in batch polling deadline. This offline experiment makes
a different comparison: existing public file and batch polling helpers
versus a caller's independently declared strict five-second policy.
The file helper documents that the in-flight request and its retries
may finish after its cooperative deadline. That behavior is not labeled
an SDK bug here.

Pinned OpenAI 3.76.1 and httpx2 2.18.2; actual public synchronous and
asynchronous `vector_stores.files.poll` and
`vector_stores.file_batches.poll`, plus the existing synchronous
`polling_deadline.poll_until` adapter calling the public retrieve
methods. A fake monotonic clock and injected mock transport make 36
invocations deterministic. No actual waiting, credentials or network.
The batch helper's never-terminal control is externally stopped after
four mock responses. Only GETs on fictional identities are allowed.

| Scenario | File sync/async with 5s polling limit | Batch sync/async | Strict local adapter, file or batch |
| --- | --- | --- | --- |
| Complete in 1s | complete | complete | done |
| Complete in 6s | complete | complete | timeout at observed 6s |
| Pending then complete in 4s | complete | complete | done |
| Pending then complete in 6s | complete | complete | timeout at observed 6s |
| Never terminal | timeout at 5s, 2 GETs | external guard at 12s, 4 GETs, 2 late | timeout at 5s, 2 GETs |
| Failed in 1s | failed | failed | failed |

For the stricter policy, all 12 adapter traces match, including the two
late-completion fixtures for each method. Eight native helper traces
accept late terminal results. The four mock GETs starting at/after the
deadline are in the two batch never-terminal controls. All native
helpers inherit the configured 60-second per-request transport timeout,
whereas the strict adapter passes the remaining budget to retrieve.
Thus even timely native responses do not meet this separately chosen
budget requirement. No inference about server processing follows.

The adapter is cooperative and cannot preempt a callback; the mock
transport deliberately ignores its read timeout, showing that even
passing a remaining budget is not a hard wall-clock guarantee. A late
response may have been received; it does not qualify as timely. The
receipt evaluates captured local observations, not actual coverage of
a distributed system. No automatic replay, deletion, remote cancel,
permission to retry, or API status claim.

## Reproduce

Use an isolated environment, install the two pinned packages, then run:

```sh
python -B examples/openai-vector-poll-deadline-replay.py
python -S -B examples/openai-vector-poll-deadline-check.py
```

The second command checks all 36 committed traces, explicit deadline
policy and independent receipt without the SDK. The [saved
observations](openai-vector-poll-deadline-observed.json) include full
local timing, transport read timeout, declared operation and terminal
state. This is an extension of the existing generic
[polling receipt](../REFERENCE.md#independently-review-a-captured-polling-deadline),
not an upstream PR or a claim of a new bug.
