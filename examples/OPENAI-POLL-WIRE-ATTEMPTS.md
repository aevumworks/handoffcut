# One logical fetch need not mean one HTTP request

The cooperative polling adapter's `max_attempts` limits fetch callback
invocations, not internal SDK dispatches. It cannot undo a late HTTP
request by rejecting its result. The earlier
[minimum-wait study](OPENAI-POLL-MINIMUM-WAIT.md) deliberately disabled SDK
retries; that premise matters for a wire-level interpretation.

This native fixture uses OpenAI Python 3.76.1 and HTTPX2 2.18.2, the
public synchronous vector-store-file retrieve call, mock HTTP and a
fictional monotonic clock. One logical fetch starts at 0 with 700 ms
remaining and a max of one fetch. A first response advances the clock
20 ms. For the first-error controls, the buffered response supplies an
800 ms retry hint. The scoped 429 budget is the SDK's documented
`openai.lib.rate_limit_retry_budget(.7)`, not a general timeout.

| Local setting | Mock GET starts (ms) | Outer outcome |
| --- | --- | --- |
| 429, one retry | 0, 820 | timeout |
| 503, one retry | 0, 820 | timeout |
| 429, scoped 429 budget | 0 | HTTP 429 |
| 503, scoped 429 budget | 0, 820 | timeout |
| 429, retries disabled | 0 | HTTP 429 |
| 503, retries disabled | 0 | HTTP 503 |
| 429, 100 ms hint and scoped budget | 0, 120 | done |
| Success | 0 | done |

All physical requests carry the original 700 ms declared read timeout,
including second attempts. There is one logical fetch in all eight
cases. With an independently chosen one-wire-attempt budget, four
traces match admission. The other four exceed the wire count; three
also start a request after the deadline. A timely second request can
still violate a one-attempt policy and reuse excessive read allowance.
An HTTP error that arrives on one allowed request may pass **admission**
without constituting successful completion.

The results do not establish actual elapsed times, provider behavior,
a hard timeout, or an SDK defect. They do not authorize retry,
cancellation, or live requests. No API requests leave the mock transport.

## Reproduce

```sh
python -B examples/openai-poll-wire-attempts.py
python -S -B examples/openai-poll-wire-attempts-check.py
python -S -B -m unittest test_poll_wire_admission
```

The first requires the pinned SDKs; the last two do not. The independent
checker validates the eight [saved traces](openai-poll-wire-attempts-observed.json)
and 24 negative controls.

The existing deadline receipt now offers a separate wire admission
mode, rather than assigning HTTP statuses the semantics of a business
terminal outcome. An independently approved contract supplies
`operation_id`, `timeout_ns`, `max_fetches`, `max_wire_attempts`, and
`require_remaining_budget`. The independent observer supplies
`operation_id`, `complete`, sequential `fetches` with start, end, and
remaining budget (all integer nanoseconds), and `wire_attempts` with
`fetch_index`, `start_ns`, and declared `read_timeout_ns` (null if
unobserved). The observer must establish exact operation/clock
association and coverage externally. The read timeout is one declared
transport budget, not proof of an end-to-end deadline.

```sh
python -S -B poll_deadline_receipt.py approved.json observed.json --wire-admission --require-contract-sha256 HEX
```

Exit 0 means admitted evidence matches; 1 indicates mismatch or
incomplete observation; 2 means invalid/unavailable. Existing deadline
receipt behavior is unchanged without the flag.
