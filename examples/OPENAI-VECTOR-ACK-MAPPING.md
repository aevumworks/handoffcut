# Preserve the acknowledgment you already received before a batch fails

The [existing upload effect-cut study](OPENAI-VECTOR-EFFECT-CUT.md) separates
local cancellation from fictional receiver commits. This complementary
study asks a more practical question: if one real SDK file upload has
already returned a successful object and another fails, can the caller
retain the **input-to-file-ID association** before handling the error?

Using the exact OpenAI 3.76.1 / httpx2 2.18.2 client and a mock HTTP transport,
one upload succeeds before a second returns 400. Other admitted requests wait
until the caller's boundary. The public native batch helper raises without
returning the intermediate file-ID map. On the success controls it returns
the batch object, not a per-input mapping; this is an optional application
requirement, not a claim that the SDK promises such a mapping.

A separate experimental asyncio adapter writes each successfully parsed
file object into a caller-owned journal and drains remaining local tasks
before propagating the original exception. The mock transport independently
captures each multipart fixture filename and the emitted response ID before
the return cut. The receipt compares the exact associations, not only a
count or the set of file IDs. Concurrent completion order may vary.

At concurrency 1, 2 and 4, the partial-failure native calls each had one
mock response before failure and exposed no intermediate mapping. The
candidate preserved that exact mapping in all three and had no new
admission after return. Three native and three candidate successful batch
controls used exactly the emitted file IDs. Only the candidate exposes
the per-input map on all six candidate cases.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2 pydantic==2.14.4
python -B examples/openai-vector-ack-mapping-replay.py
python -S -B -m unittest test_upload_ack_mapping_receipt -v
```

The dependency-free receipt accepts an independently pinned JSON
`{"input_ids":["a","b"]}` and an observation with
`trace_complete`, `reference`, `caller_at_return`, and `caller_final`.
Each mapping is an object from approved input identity to a unique file
ID. Use `--require-roster-sha256`; exit 0 exact/stable, 1 missing,
unexpected, different or changed-at-return identity, 2 unavailable.
It never prints actual input or object IDs. [Projected results](openai-vector-ack-mapping-observed.json).
No real provider calls, cleanup, deletion, reuse, retry, or rollback
authorization. Even a successfully observed response is not proof a
real remote object still exists; a cancelled request may already have
had effects. This is complementary research, not a duplicate upstream
report or patch for [#4568](https://github.com/openai/openai-python/issues/4568).

## Multiple identical filenames and identical payloads

The preceding failure fixture has unique filenames and uses them as
explicit fixture identities. Do not use that shortcut for arbitrary
file batches. Four separate fictional jobs below include three files
named `report.txt`, two with exactly the same content.
An actual SDK MockTransport independently parses the multipart file
name and bytes and records a distinct synthetic response ID. A special
`X-Fixture-Job` header is used solely to identify the local test
observation; no provider support for that header is assumed.

| Application mapping key | Correct job associations | Result |
| --- | ---: | --- |
| Filename | 2/4 | ambiguous |
| Content SHA-256 | 3/4 | ambiguous |
| Independently approved explicit job ID | 4/4 | exact |

All three strategies use actual parsed SDK responses. The filename and
digest keys overwrite existing associations even though all four
uploads complete and receive distinct object IDs. The independent
acknowledgment receipt rejects the resulting duplicate object mappings
as unavailable; it does not infer which job owned the lost identity.
The explicit-job closure keeps all four associations. The successful cases run at concurrency 1 and 4 with both forward and
reversed input order (12 conditions, 48 mock uploads).

Six additional controlled partial-failure cases force the two
byte-identical, same-name files to return and be parsed before the
third request rejects. At concurrency one the fourth is not started;
at concurrency four it is admitted and held, then locally cancelled.
The independently observed successful responses are exactly two in
each case. Filename and digest keys lose one of those two mappings;
explicit job identity preserves both, including when the error reaches
the caller. All admitted local tasks have settled before return.
Together the 18 conditions contain 69 actual mock uploads. Every
projected result matches in normal and optimized Python.

```sh
python -B examples/openai-vector-job-identity-replay.py
```

[Recorded observations](openai-vector-job-identity-observed.json).
These are controlled application bookkeeping alternatives, not a claim
that the provider or SDK wrongly deduplicates files. The journal
still does not authorize replay, cleanup, overwrite or any external
action.
