# Share pending work without letting one waiter own the operation

A caller waiting for an expensive local initialization should not be the only
owner of that initialization. Other callers with the same approved compatibility
key may still need the result. Conversely, work that no current caller needs
should not run indefinitely by default. This small asyncio primitive owns
pending work independently and requests cooperative cancellation when the last
waiter departs.

```python
from shared_inflight import SharedInflight

# load_local_index is an application-defined asynchronous local operation.
pool = SharedInflight(load_local_index)
result = await pool.get("index:revision-7:approved-options", timeout=10)
```

The caller supplies a complete, immutable compatibility key; the helper does
not infer equivalence between models/options or combine different keys.
Each waiter has its own total timeout. One departing waiter leaves the shared
owner running for remaining waiters. When the last leaves, cancellation is
requested; a new request for the same key must wait for that generation to
settle before starting another. If the owner does not cooperate with
cancellation, a later wait can time out rather than overlap an unfinished
operation. Failures are shared by current waiters, not silently retried.
A later explicit request can start a new generation after settlement.

This primitive is local, single-event-loop, and shares **pending work only**.
It is not a cache, a post-return resource lease, a distributed lock, a
remote service settlement promise, or a way to force stop arbitrary work.
No shell, network, model or GPU calls are made by the implementation.

## Actual asyncio evidence

Inspired by an ordinary shared-initialization reliability discussion
([Ollama #21149](https://github.com/ollama/ollama/issues/21149)); we did not
run or modify Ollama or recreate the reported server sequence. The tests
use only fictional coroutine work with local event barriers:

- Every departing-waiter subset for groups of 2, 3 and 4, in both departure
  orders (56 actual asyncio trials).
- Independent compatibility keys, timeout isolation, shared failure,
  active-key budget, and a cancellation-cleanup barrier that proves that
  a replacement generation does not overlap the previous one.

```sh
python -S -B -m unittest test_shared_inflight -v
```

The new module runs with the existing offline suite. It intentionally differs
from [`SharedClose`](shared_close.py), whose cleanup owner remains retained
even when no waiter remains: initialization and required cleanup are different
lifecycle policies.
