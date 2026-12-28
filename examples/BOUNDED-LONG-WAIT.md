# Preserve a finite polling wait without overflowing Node timers

The [actual SDK replay](OPENAI-POLL-INTERVAL-REPLAY.md) demonstrates that an oversized explicit interval becomes a one-millisecond timer. Ignoring an invalid option and falling back avoids overflow but may shorten the caller's intended wait by days.

The independent local helper [bounded-long-wait.mjs](../bounded-long-wait.mjs) implements a different, explicit policy: finite, nonnegative integer milliseconds up to 365 days; native chunks at most 2,147,483,647 milliseconds and at most 256 sleeps. It rejects Infinity, NaN, negative, fractional and over-budget intervals rather than guessing. A monotonic nanosecond clock recomputes remaining time after each wait, including early and late wakes. It completes only after the measured deadline, stops on abort, and fails on a regressing clock or exhausted explicit sleep budget. It does not persist timers across process restart or establish a distributed clock guarantee.

```js
import { waitLongMs } from "./bounded-long-wait.mjs";
await waitLongMs(2592000000, { signal }); // 30 days, if explicitly chosen
```

The default would actually wait that long; do not run this as a quick test. The helper makes no network calls and does not automatically poll or dispatch after waking. It is not a drop-in SDK modification and does not reinterpret server hints or legacy zero/negative/NaN options.

```sh
node examples/try-long-wait.mjs
node --test test/bounded-long-wait.test.mjs
```

The quickstart uses a fictional monotonic clock for multi-day intervals, including early-wake/oversleep and rejecting unbounded input; actual native timers verify a short deadline and cancellation of a registered long timer without waiting for days. [Recorded expected output](try-long-wait-observed.json). No model, provider or actual polling request.
