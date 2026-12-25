import assert from 'node:assert/strict';
import { Worker, isMainThread, parentPort } from 'node:worker_threads';
import { once } from 'node:events';
import OpenAI from 'openai';

function fields(error) {
  return { kind: error.constructor.name, status: String(error.status ?? 'absent'),
    code: String(error.code ?? 'absent'), request_id: String(error.requestID ?? 'absent') };
}
if (!isMainThread) {
  const h = new Headers({'x-request-id':'fixture-id'});
  for (const [id,status,code] of [
    ['bad-request',400,'fixture'], ['rate-a',429,'fixture-a'],
    ['rate-b',429,'fixture-b'], ['server',500,'fixture']
  ]) {
    const e = OpenAI.APIError.generate(status,{error:{code,message:'synthetic'}},undefined,h);
    parentPort.postMessage({id,raw:e,facts:fields(e)});
  }
  for (const [id,e] of [
    ['timeout',new OpenAI.APIConnectionTimeoutError()],
    ['plain',new OpenAI.OpenAIError('synthetic')],
  ]) parentPort.postMessage({id,raw:e,facts:fields(e)});
  parentPort.close();
} else {
  const worker = new Worker(new URL(import.meta.url));
  const cases = [];
  worker.on('message', ({id,raw,facts}) => {
    assert.deepEqual(fields(raw),{kind:'Error',status:'absent',code:'absent',request_id:'absent'});
    cases.push({id,trial:id,handoff:JSON.stringify(fields(raw)),facts,allow:['classify:'+id]});
  });
  const [exit] = await once(worker,'exit');
  assert.equal(exit,0);
  assert.equal(cases.length,6);
  console.log(JSON.stringify({costs:{kind:1,status:1,code:1,request_id:1},cases},null,2));
}

