# Worker thread error handoff: successful delivery can lose metadata

This is a separate counterpart to the [Python process pool experiment](PYTHON-SDK-PROCESS-POOL.md). Node 24.24.0 and published OpenAI Node SDK 7.82.1 were used in an actual worker thread, using locally constructed errors and invented request identifiers. No service requests, credentials, or external task execution.

A worker sent an SDK Error instance through `postMessage`, together with an explicitly selected failed-job metadata record. On the receiving side the raw Error instance arrived, but its custom class name and status, code and request identifier properties did not survive. The plain record retained all selected fields in all four examples. Unlike the Python process pool test, the Node worker survived and completed a subsequent marker message.

| Fixture | Raw received class | Raw status/code/request ID | Explicit failed record |
|---|---|---|---|
| 400 | Error | absent | BadRequestError, 400, code and ID |
| 429 | Error | absent | RateLimitError, 429, code and ID |
| 500 | Error | absent | InternalServerError, 500, code and ID |
| Timeout | Error | absent | APIConnectionTimeoutError; no HTTP status |

These are two identical actual runs. This experiment concerns four selected metadata fields, not the full Error payload, message, stack, cause or transport of arbitrary values. It does not show that all worker implementations lose the same fields or that a status alone determines how to retry. The receiving code must inspect the explicit failed outcome; a delivered message is not proof of job success.

## Reproduce

In an isolated directory install `openai@7.82.1` with package scripts disabled, save as `worker-error-replay.mjs`, then run `node worker-error-replay.mjs`.

```js
import assert from 'node:assert/strict';
import { Worker, isMainThread, parentPort } from 'node:worker_threads';
import { once } from 'node:events';
import OpenAI from 'openai';

function snapshot(error) {
  return {
    kind: error.constructor.name,
    status: error.status ?? null,
    code: error.code ?? null,
    request_id: error.requestID ?? null,
  };
}
if (!isMainThread) {
  const headers = new Headers({'x-request-id':'fixture-id'});
  for (const status of [400,429,500]) {
    const error = OpenAI.APIError.generate(status, {error:{code:'fixture',message:'synthetic'}}, undefined, headers);
    parentPort.postMessage({fixture:String(status), direct:error, record:{outcome:'failed',...snapshot(error)}});
  }
  const error = new OpenAI.APIConnectionTimeoutError();
  parentPort.postMessage({fixture:'timeout',direct:error,record:{outcome:'failed',...snapshot(error)}});
  parentPort.on('message', msg => {
    if (msg === 'next') {
      parentPort.postMessage({next:'completed'});
      parentPort.close();
    }
  });
} else {
  const worker = new Worker(new URL(import.meta.url));
  const events = [];
  worker.on('message', event => {
    if (event.next) {
      assert.equal(event.next,'completed');
      console.log(JSON.stringify(event));
      return;
    }
    const actual = snapshot(event.direct);
    const {outcome,...expected} = event.record;
    assert.equal(outcome,'failed');
    assert.equal(actual.kind,'Error');
    assert.equal(actual.status,null);
    assert.equal(actual.code,null);
    assert.equal(actual.request_id,null);
    assert.notDeepEqual(actual,expected);
    events.push(event.fixture);
    console.log(JSON.stringify({fixture:event.fixture,direct:actual,explicit:event.record}));
    if (events.length===4) worker.postMessage('next');
  });
  const [code] = await once(worker,'exit');
  assert.equal(code,0);
  assert.deepEqual(events,['400','429','500','timeout']);
}
```
