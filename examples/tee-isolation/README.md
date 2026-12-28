# Keep one stream consumer's in-place edits out of another branch

OpenAI Node's `Stream.tee()` is a useful shared stream, not necessarily a
copy of each nested record. An application can have one consumer
normalizing or redacting its copy while another consumes the original.
These are controlled application-level isolation observations, not an
SDK defect claim.

Seven actual OpenAI Node 7.82.1 requests use an in-memory SSE fixture
and no external provider. The fixture includes three invented audio
event records and absent finish-reason fields. The current SDK normalizes
the absent values to explicit null in the direct and ordinary tee
branches, consistent with the expected behavior in
[issue #3261](https://github.com/openai/openai-node/issues/3261).

| Branch arrangement | Untouched consumer |
| --- | --- |
| Both read-only | Exact transcript and reason |
| First branch edits the shared nested record in place | Both edited records changed |
| Both consumers use isolated copies | Exact transcript and reason |
| Only the late consumer clones after first edits shared record | Both edited records changed |
| Isolated first branch canceled before first read | Sibling exact |
| Isolated first branch canceled after first read | Sibling exact |

Use the small explicit adapter, not a change to the SDK:

```javascript
import {isolatedTee} from './isolate-stream-events.mjs';
const [loggingEvents, renderEvents] = isolatedTee(stream);
```

Each returned branch clones a plain SSE event with structuredClone before
handing it to its consumer and forwards cancellation to the underlying
iterator, including cancellation before any read. Both consumers must use
the adapter; retaining a raw branch and editing it can still affect later
reads. Use one consumer per branch. Source or clone failure releases the
branch without masking its original error.

This avoids accidental in-process mutation for cloneable data; it does not
supply privacy isolation, remove confidential data, bound slow-consumer
buffer growth, establish audio playback, or guarantee behavior for arbitrary
SDK class instances. It does not retry or dispatch any work.

```sh
cd examples/tee-isolation
npm ci --ignore-scripts
node replay.mjs
```

[Normalized native observations](observed.json) contain only invented
event fields. The helper requires Node 20+; the SDK replay uses Node 24.24.

## Optional bounded, lossless event fanout

When both consumers must observe every event, independent copying alone
does not place a bound on a slow consumer's pending records. Use
[`boundedEventFanout`](../../bounded-event-fanout.mjs) directly on a
single source iterator rather than on a native tee branch:

```javascript
import {boundedEventFanout} from './bounded-event-fanout.mjs';
const {branches: [display, logging], snapshot} =
  boundedEventFanout(stream, {capacity: 4});
// Consume display and logging concurrently. Explicitly close a branch
// if it is no longer needed.
```

A separate actual OpenAI Node 7.82.1 SSE experiment uses 128 invented
events. Native tee delivers all 128 to its fast consumer before the
second consumes any; the late consumer then also sees all 128. With
capacity 4, the explicit adapter permits four source events, holds
four copied events for the unread sibling, and leaves the fifth fast
read pending **without another source pull**. Once the slow consumer
reads, both receive exactly 128 in order. Explicitly closing the slow
branch instead releases its pending copies and the fast branch receives
all 128. Maximum retained queue length never exceeds four.

This is an event-count bound for this adapter, not a bound on event byte
size, HTTP buffering, full process memory or network traffic. Lossless
backpressure deliberately stalls the faster consumer if a sibling
stops reading. If that tradeoff is unacceptable, applications must
choose an explicit loss/close policy rather than silently drop events.
Each branch is single-consumer; overlapping next calls are refused.
Closing both active branches requests cooperative source return once;
a source or cleanup that ignores cancellation can still block. No
privacy isolation or provider retry is implied.

Four deterministic tests exercise queue limits, preservation of prior
buffered events on error, close-before-reserved-pull, and overlapping
read refusal. The [normalized actual SDK replay](bounded-observed.json)
records the exact admission and queue counts, not timing.

```sh
node bounded-replay.mjs
```
