# Closing an outer async generator does not prove connection release

Public [openai-python issue #4567](https://github.com/openai/openai-python/issues/4567)
reports an abandoned async stream holding a connection until cyclic
garbage collection, and supplies an upstream candidate patch. This
independent replay does not apply that patch or submit competing work.

Run in an isolated Python 3.12 environment:

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2 pydantic==2.14.4
python -B examples/openai-async-stream-release-replay.py
```

The actual SDK sends requests exclusively to a temporary loopback HTTP/1.1
server that reads the full request and supplies a fictional SSE chunk.
The connection pool has a single slot. The first stream is either
abandoned after reading a chunk, explicitly closed, closed through its
context manager, or consumed through the terminal frame. The receiver
independently counts accepted requests and observes the first socket
closing. A weak reference records whether the original SDK object
remains alive. Cyclic GC is temporarily disabled to make the control
repeatable; it is restored afterwards.

| First stream | First socket closed before probe | Probe before GC | Probe after GC |
| --- | --- | --- | --- |
| Outer wrapper closed only | No | PoolTimeout | OK |
| Wrapper enters SDK async context | Yes | OK | OK |
| Explicit SDK close | Yes | OK | OK |
| Terminal frame consumed | Yes | OK | OK |

The first request yields the same fictional content for every case.
The abandoned outer wrapper closes normally, yet the server sees only
one accepted request before GC, versus two with each positive control.
Three repeated runs reproduced identical observations in the isolated
local environment. The workaround keeps the actual stream inside the
wrapper's context rather than depending on disposal timing:

```python
async def tokens(client, **request):
    stream = await client.chat.completions.create(**request, stream=True)
    async with stream:
        async for chunk in stream:
            yield chunk
```

A consumer must still close or exhaust its own wrapper. This narrow
test is not a claim about production timing, every HTTP transport,
default pool saturation, or an upstream fix. It does not send any
request to a hosted API, use credentials, or measure tokens.

## Cancellation location matters

The same loopback test now includes four additional cases in which a
consumer task is cancelled after receiving its first token. An event
ensures the task has reached the next await before cancellation; the
caller observes the same propagated `CancelledError` in all four.

| Where the cancelled task is waiting | SDK context | First socket closed | Probe before forced GC |
| --- | --- | --- | --- |
| Next SDK stream read | No | Yes | OK |
| Next SDK stream read | Yes | Yes | OK |
| Independent downstream await | No | No | PoolTimeout |
| Independent downstream await | Yes | Yes | OK |

The independent downstream await represents a consumer paused on its
own work, not a simulated API read. The naked SDK stream can remain
paused and retain its connection even when the consuming task
successfully propagates cancellation. An explicit SDK context around
both iteration and downstream work releases it in these controls.
This does not imply that every downstream cancellation leaks, or that
all SDK versions behave identically. The result is scoped to the
actual pinned SDK and this loopback transport.

## The caller must own its wrapper as well

Three additional modes use the same installed SDK and one-slot transport.
A retained outer generator whose body enters the SDK context can still hold
the connection when its caller merely breaks iteration. Explicitly closing
that retained generator recovers the next probe **before forced GC**.
Using the standard-library `aclosing` context at the caller boundary releases
the socket before the next probe; a wrapper with `finally: await stream.close()`
also succeeds when the caller closes it.

| Consumer action | First socket closed before probe | Probe before GC |
| --- | --- | --- |
| Break, retain wrapper that owns SDK context | No | PoolTimeout |
| Break inside caller's aclosing context | Yes | OK |
| Close wrapper with explicit finally | Yes | OK |

```python
from contextlib import aclosing
async with aclosing(tokens(client, **request)) as chunks:
    async for chunk in chunks:
        # A decision to stop now is safe under the two nested contexts.
        break
```

For the controlled **one-slot abort** experiment, the dependency-free
receiver receipt requires an independently chosen roster of modes,
server-observed first socket disconnection before the next probe,
successful pre-GC probe, and exactly two accepted requests before GC.
The normal return of the outer generator and a later GC recovery are
not substitutes. This is not a general connection-pool or HTTP/2
validator; supply only genuine independent probe snapshots.

```sh
python async_release_receipt.py examples/openai-async-stream-release-observed.json context_aclosing_break finally_wrapper
python -S -B examples/async-release-checks.py
```

Exit 0 qualifying, 1 mismatch, 2 invalid; missing modes and duplicate
observations fail closed. The raw producer remains the existing loopback
script (no API access).

## Concurrent close completion is not receiver settlement

The ordinary wrapper-release experiment above measures an actual
one-connection loopback pool. A separate native SDK experiment checks
a different boundary: two concurrent callers closing the **same**
stream while its mock transport's `aclose()` is deliberately paused.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-overlapping-close-replay.py
```

The pinned SDK and HTTPX2 run four repetitions of each policy/first
waiter cancellation combination (16 actual SDK scenarios). All use
MockTransport with an independently instrumented synthetic receiver
release flag, not a live network or actual connection pool.

| Policy | Second return before receiver gate opens | First waiter cancelled | Transport closes |
| --- | --- | --- | --- |
| Direct concurrent closes | yes | no | one |
| Direct concurrent closes | yes | yes | two, only after explicit retained-owner recovery |
| Single shared close task, shielded waiters | no | no | one |
| Single shared close task, shielded waiters | no | yes | one |

In all eight direct scenarios, the second close returned normally
while the mock receiver had not released. `response.is_closed` was
already true. Cancelling the first close resets that flag and can
leave the receiver unreleased even though the second caller already
returned. An explicitly retained owner can close again; this is not
authority for automatic replay of an operation. With the shared task
and two shielded waiters, the second return sees the mock release,
including when the first waiter is cancelled. A bounded owner task
is retained and joined in this fixture; shielding alone does not
guarantee an actual transport's cleanup completes, and a cancelled
waiter does not mean cleanup is settled.

[Recorded native results](openai-overlapping-close-observed.json).
This experiment is not a measured production failure rate, actual
connection-pool leak, or upstream patch. The selected transport
controls make the timing intentional; they distinguish return
acknowledgement from completion of the delegated close.

### Reuse one retained async close owner

The dependency-free [SharedClose](../shared_close.py) component owns one
callback task for a particular resource and joins it from multiple
waiters on one event loop. The native overlapping-close SDK experiment
now uses this actual component for its shared-task control.

```python
from shared_close import SharedClose

# One instance per locally owned stream. Retain it until settled.
owner = SharedClose(stream.close)
await owner.wait(timeout=2.0)
```

A wait timeout or waiter cancellation does not cancel the owned callback
or start a new close. The same instance can be joined later; its
`status` distinguishes not started, pending, callback returned, owner
failed, and owner cancelled. Owner failure or cancellation is sticky;
an operator must explicitly examine the underlying resource before
choosing any new close or recovery. The component does not start
itself until a caller waits, and does not perform a retry, dispatch or
model call.

Five dependency-free tests exercise two waiters with one cancellation,
a timed-out waiter joining later, callback failure, owner cancellation
and invalid timeout. Both the native SDK and the local component tests
use independently controlled release events. A timeout bounds the
**waiter**, not a callback that never returns or ignores cancellation.
The application must retain and own the pending task; `callback_returned`
never constitutes independent proof that a remote effect or socket has
settled.

```sh
python -S -B -m unittest test_shared_close -v
```
