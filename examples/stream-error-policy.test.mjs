import test from 'node:test';
import assert from 'node:assert/strict';
import {classify} from '../stream_error_policy.mjs';
const base={http_status:200,error_status:null,error_type:'server_error',phase:'stream',
received_chunks:0,committed_chunks:0,replay_authorized:true,effect_state:'none_confirmed'};
test('in-band type stays distinct from HTTP status',()=>{
 const x=classify(base);assert.equal(x.may_retry,true);assert.equal(x.error_status,null);assert.equal(x.http_status,200);
 assert.equal(classify({...base,error_type:'fictional'}).may_retry,false);
 assert.equal(classify({...base,http_status:500,error_status:500,phase:'http',error_type:'invalid_request_error'}).category,'conflicting');
});
test('authorization, effect and committed output are independent blockers',()=>{
 for(const bad of [{...base,replay_authorized:false},{...base,effect_state:'unknown'},
   {...base,effect_state:'committed'},{...base,received_chunks:1,committed_chunks:1}])assert.equal(classify(bad).may_retry,false);
 const x=classify({...base,received_chunks:3});assert.equal(x.may_retry,true);assert.equal(x.discard_buffer_required,true);
});
test('inconsistent transport or chunk evidence refuses',()=>{
 for(const bad of [{...base,error_status:500},{...base,received_chunks:1,committed_chunks:2},
 {...base,http_status:500},{...base,phase:'http'},{...base,replay_authorized:1}])assert.throws(()=>classify(bad));
});

import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
test('CLI verdicts: explicit approval, refuse and malformed',()=>{
 const root=mkdtempSync(join(tmpdir(),'stream-policy-'));
 try{
  const p=join(root,'failure.json');
  const run=()=>spawnSync(process.execPath,[join(import.meta.dirname,'..','stream_error_policy.mjs'),p],{encoding:'utf8'});
  writeFileSync(p,JSON.stringify(base));assert.equal(run().status,0);
  writeFileSync(p,JSON.stringify({...base,replay_authorized:false}));assert.equal(run().status,1);
  writeFileSync(p,'{');assert.equal(run().status,2);
 }finally{rmSync(root,{recursive:true,force:true});}
});
