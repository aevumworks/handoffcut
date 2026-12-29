# The same polling hints, different wait policies in Python and Node

A polling deadline does not determine how the next interval is chosen.
Using the mock transport, we tested both vector-store file and batch
polling on OpenAI Python 3.76.1 (sync and async, HTTPX2 2.18.2) and
OpenAI Node 7.82.1 (Node 24). All 24 calls returned completed after four
fictional GETs: 96 mock requests. There was no real API or credential.
Python records the SDK's sleep argument with a local hook; Node records
the requested and actual registered timer interval from its native timer
implementation, not elapsed time. Node timers use the real timer with
the observed small intervals; an abort signal enables the SDK's abortable
sleep path.

| Three pending response hints (ms) | Python sync/async | Node |
| --- | --- | --- |
| 10, 40, 90 | 10, 10, 10 | 10, 40, 90 |
| 90, 40, 10 | 90, 90, 90 | 90, 40, 10 |
| 40, 40, 40 | 40, 40, 40 | 40, 40, 40 |
| 10, 40, 90 + explicit 25 | 25, 25, 25 | 25, 25, 25 |

The Python helper latches the first hint; Node observes each response in
these cases. An independently selected each-hint policy accepts 8/8
Node traces and 8/16 Python traces, including the fixed-interval
controls. The first-hint policy is also supported by the receipt.
Different scheduled waits do not establish a provider contract,
actual traffic change, latency guarantee, or an SDK bug.

The standalone receipt checks an exact pinned policy, complete admitted
observation, wait sequence and explicit override headers. It does not
initiate or authorize polling, inspect request contents, time an actual
response, enforce a deadline, or establish capture coverage.
See the separate [deadline receipt](OPENAI-VECTOR-POLL-DEADLINE.md).

## Reproduce
With Node 24 and the two pinned SDKs installed in isolated environments:

```sh
node examples/openai-poll-hint-evolution.mjs
python -B examples/openai-poll-hint-evolution.py
python -S -B examples/openai-poll-hint-check.py
```

The last command requires neither SDK. It verifies all 24 saved
observations and rejects 72 changed coverage/sequence/header controls.
For other admitted traces, the policy modes are `each-hint`,
`first-hint` (explicit positive integer `fallback_ms` when absent),
and `fixed` (explicit positive integer `interval_ms`, null fallback).
All values are integer milliseconds between 1 and 2,147,483,647.
Use null for the unused interval/fallback. Only a completed sequence
of pending-response hints and waits with one header per request,
including the terminal request, is in scope.

```sh
python -S -B poll_hint_policy_receipt.py policy.json trace.json --require-policy-sha256 HEX
```

Exit 0 matches the chosen policy; 1 indicates mismatch or incomplete
evidence; 2 indicates invalid/unavailable input. No automatic retries.
