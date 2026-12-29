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

## Bound the in-process roster before invoking callbacks

`FixedRoster(expected)` accepts only the explicit owner/call roster and
reserves each attempt before entering callback code. It retains at most
one small outcome per approved call; a repeated or foreign identity is
refused before execution. A BaseException leaves an attempted but
unsettled call and **does not** permit automatic retry. The roster is
single-threaded and in-process only. It is not a durable exactly-once
mechanism or outside authorization.

For receiver-side CLI checks, retain the independently approved JSON plan
(`{"outcomes":[...]}`) and its SHA-256 before executing callbacks. The
observed object is `{"plan_sha256":"...","outcomes":[...]}`; each outcome
has `owner`, `call_id`, `status` (`ok`/`error`), `error_type` (null/type name).

```sh
python -S -B owned_callback_receipt.py plan.json observed.json --require-plan-sha256 APPROVED_SHA256
```

Exit 0 exact roster/state, 1 different, 2 invalid/unavailable. The report
contains counts/digests, not callback arguments, error text, or row IDs.
Reordering delivery is allowed; owner substitution and missing calls are
not. The digest binds evidence to the approved plan, not to an authenticated
execution event; this is not a memory-lifetime measurement.

`python -S -B owned_callback_cli_replay.py` exercises seven actual scheduled
attempts with two owners sharing local IDs. Four callbacks execute and
three repeated/foreign calls are refused before the synthetic effect.
Seven CLI decisions check exact, reversed, missing, swapped, duplicate and
stale bindings. No callbacks are invoked by the receiver itself.
