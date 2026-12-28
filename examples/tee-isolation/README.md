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
