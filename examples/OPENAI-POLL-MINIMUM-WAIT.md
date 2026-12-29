# A polling deadline is not a minimum interval

All 20 finite mock runs below meet the existing independently pinned
strict deadline policy. Eight still violate a separately chosen minimum
wait. This is a composition experiment, not a claim that an SDK promises
a provider hint is a mandatory minimum.

The synchronous `polling_deadline.poll_until` adapter accepts an optional
`minimum_wait_ns(payload)` callback for pending responses. It returns a
positive bounded integer nanosecond value or None. The adapter chooses
the larger of local exponential backoff and the caller's minimum,
measured from the observed prior response end. That may exceed the normal
backoff cap; the overall deadline still takes priority. An early wake
must advance the monotonic clock; it is rechecked up to a bounded 64
sleep calls. Failure to advance, malformed minimum or exhausted wake
budget raises before another retrieval. The default legacy path is
unchanged. This is cooperative, not hard wall-clock preemption.

The actual OpenAI Python 3.76.1 file and batch retrieve methods receive
the remaining transport allowance, using HTTPX2 2.18.2 in-memory mock
GETs. A chosen local policy treats the positive fictional hint as a
minimum, and sets local backoff to 200 ms. Each response advances a
fictional clock by 20 ms. The callback explicitly extracts the supplied
fixture's hint; this is not automatic behavior for external headers.

| Scenario (either file or batch) | Deadline only request starts (ms) | Deadline + minimum wait |
| --- | --- | --- |
| Rising 100,600,200 | 0,220,440,660 | 0,220,840,1060 |
| Decreasing 600,100,100 | 0,220,440,660 | 0,620,840,1060 |
| Rising, deadline 700 | 0,220,440,660, done | 0,220, timeout |
| Early sleep returns after at most 100 | 0,120,240,360 | 0,220,840,1060 |
| Constant 100 | 0,220,440,660 | unchanged |

20 actual adapter invocations, 76 mock requests, zero live API calls.
Both endpoints show the same tradeoff. All 10 guarded traces pass the
strict deadline and chosen pacing rule. Two constant controls also
pass without the guard. All other 8 unguarded traces start too early.
In the tight deadline case the guarded adapter does not return a
completion; waiting until the chosen minimum is incompatible with
another request before the deadline. An independent checker detects
20 introduced early starts without failing the deadline receipt.

```sh
python -B examples/openai-poll-minimum-wait.py
python -S -B examples/openai-poll-minimum-wait-check.py
python -S -B -m unittest test_poll_minimum_wait
```

The first command requires the pinned SDK dependencies; the others
require neither. See [saved virtual observations](openai-poll-minimum-wait-observed.json).
No prediction of provider latency, request cost, remote cancellation
or permission to retry. Each caller must establish its policy and
need to make another request separately.
