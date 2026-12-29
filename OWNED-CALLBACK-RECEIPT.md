# Callback failure receipts without retaining exception graphs

[CPython #165036](https://github.com/python/cpython/issues/165036) describes
reference cycles in asyncio, including `Handle._run` on callback errors.
This controlled CPython 3.12.16 replay schedules actual synchronous failing
callbacks with weakly observed payloads and an error handler that retains
only exception type names. Automatic *cyclic* GC is disabled for both modes,
and an explicit collection runs after the observed lifetime boundary.
In 24 trials (1/4/16/64 callbacks, 1/128/512 KiB payloads, two modes),
all 255 native failures report correctly but retain their payloads until
explicit collection. At most 32 MiB of known payload bytes remain live in
one trial. All 255 owned-callback failures also report correctly, with zero
payloads surviving the scheduler barrier in these fixtures. Both modes have
zero payloads after collection. This is a deterministic reference-lifetime
experiment, **not** a leak under normal GC, an RSS estimate or a universal
memory-savings benchmark.

Opt-in `invoke(owner, call_id, callback, emit, *args, **kwargs)` fits a
synchronous, outcome-only notification boundary. The owner controls the
callback and chooses to retain only a compact error type, with no exception,
traceback, arguments or error message. `review(expected, observed)` checks
unique owner + call identities, exact states, missing/extra outcomes, and
rejects a duplicate even if final totals match. The sink itself must be
bounded and reliable. BaseException and sink failures propagate; the helper
is not a framework-wide exception handler or a replacement for task result
propagation, async callback execution, or traceback diagnostics. It does not
force GC, mutate exceptions or claim to prevent callbacks themselves from
retaining data.

```sh
python -S -B -m unittest test_owned_callback_receipt
python -S -B owned_callback_replay.py
```

Only synthetic callback payloads were used; no external calls or real agent
runs. The native report is committed for exact replay.
