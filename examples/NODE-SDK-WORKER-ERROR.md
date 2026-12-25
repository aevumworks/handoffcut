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

## Exact classification ceiling for six observed records

The independent follow-up expanded the actual worker exercise to six
synthetic labels: 400, two 429 cases with different invented error
codes, 500, timeout, and plain OpenAIError. It captures only the
selected received fields as the observation; the message, stack and
outer fixture ID are **not** included in that observation. The allowed
outputs are diagnostic class labels only, not retry or execution
decisions. This is a deliberately restricted observation contract.

Two actual SDK runs produced identical
[observed records](worker-error-observed.json); no raw exception
message or real request data is distributed. On this finite fixture
the exact HandoffCut solver gives:

| Additional source fields retained | Best attainable correct labels |
| --- | ---: |
| None | 1/6 |
| kind | 5/6 |
| status | 4/6 |
| code | 4/6 |
| request_id | 2/6 |
| status + code | 5/6 |
| kind + code | 6/6 |

The cheapest fixed set is two unit-cost fields, kind and code. The
adaptive plan also needs at most two reads. The independent Python
verifier accepted the generated certificate. This does not prove
that these fields suffice on other errors, that a real worker loses
all information, or that a known category authorizes retrying.

Run the SDK replay with the package installed in an isolated copy
of the repository (Node 24.24.0, openai 7.82.1):

    node examples/node-worker-classification.mjs

The checked-in observation is enough to run the solver without SDK
installation:

    node cli.mjs compile examples/worker-error-observed.json > plan.json
    python verify.py examples/worker-error-observed.json plan.json
    node --test test/node-worker-classification.test.mjs

A fresh checkout with this regression added ran all 28 Node tests locally, with no skips.
