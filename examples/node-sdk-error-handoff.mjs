// Offline synthetic transport observations using the installed SDK.
import { readFileSync } from 'node:fs';
import OpenAI from 'openai';

const version = JSON.parse(readFileSync(new URL('./package.json', import.meta.resolve('openai')), 'utf8')).version;
const errors = [
  {type:'rate_limit_error',code:'rate_limit_exceeded',message:'fixture error',param:null},
  {type:'server_error',code:'server_error',message:'fixture error',param:null},
];
const results = [];
for (const method of ['plain','raw','helper']) {
  for (const named of [true,false]) {
    for (const nested of [true,false]) {
      if (method === 'plain' && (!named || !nested)) continue;
      for (const payload of errors) {
        const transportStatus = method === 'plain' ? (payload.type === 'rate_limit_error' ? 429 : 500) : 200;
        const event = nested ? {type:'error',error:payload} : {...payload,type:'error'};
        const body = method === 'plain' ? JSON.stringify({error:payload}) :
          (named ? 'event: error\n' : '') + 'data: ' + JSON.stringify(event) + '\n\n';
        let requests = 0;
        const client = new OpenAI({
          apiKey:'offline-fixture', maxRetries:0, baseURL:'https://offline.invalid/v1',
          fetch:async () => {
            requests++;
            return new Response(body,{status:transportStatus,headers:{
              'content-type':method === 'plain' ? 'application/json' : 'text/event-stream',
              'x-request-id':'req_fixture',
            }});
          },
        });
        const req = {model:'fixture',input:'fixture'};
        const row = { method, named, nested, fixtureCode:payload.code, transportStatus,
          threw:false, errorName:null, errorStatus:null, errorCode:null, errorType:null,
          errorRequestId:null, yieldedCode:null };
        try {
          if (method === 'plain') await client.responses.create(req);
          else {
            const stream = method === 'raw' ? await client.responses.create({...req,stream:true}) :
              client.responses.stream(req);
            for await (const item of stream) if (item.type === 'error') row.yieldedCode = item.code ?? null;
          }
        } catch (error) {
          row.threw = true;
          row.errorName = error.constructor.name;
          row.errorStatus = error.status ?? null;
          row.errorCode = error.code ?? null;
          row.errorType = error.type ?? null;
          row.errorRequestId = error.requestID ?? null;
        }
        if (requests !== 1) throw new Error('expected exactly one local fetch');
        results.push(row);
      }
    }
  }
}

function ceiling(project) {
  const groups = new Map();
  for (const row of results) {
    const key = JSON.stringify(project(row));
    if (!groups.has(key)) groups.set(key, new Map());
    const counts = groups.get(key);
    counts.set(row.fixtureCode, (counts.get(row.fixtureCode) ?? 0) + 1);
  }
  return [...groups.values()].reduce((n, counts) => n + Math.max(...counts.values()),0);
}
console.log(JSON.stringify({version, cases:results.length, results, ceilings:{
  error_status:ceiling(row=>row.errorStatus),
  thrown_code:ceiling(row=>row.errorCode),
  observed_code:ceiling(row=>row.errorCode ?? row.yieldedCode),
}},null,2));
