import test from 'node:test';import assert from 'node:assert/strict';import {reviewPagination} from '../page_request_receipt.mjs';
const a=[{after:null,request_id:'r1',has_more:true,ids:['a']},{after:'a',request_id:'r2',has_more:false,ids:['b']}];
test('requires source transport and page-specific IDs, roster, cursor and terminal',()=>{
 assert.equal(reviewPagination(['a','b'],a,a).matched,true);
 for(const edit of [
 p=>{p[1].request_id=null},p=>{p[1].after='other'},p=>{p[0].has_more=false},p=>{p[1].ids=['a']},p=>{p[1].request_id='r1'},p=>{p.pop()}
 ]){const p=structuredClone(a);edit(p);assert.equal(reviewPagination(['a','b'],p,p).matched,false);}
 const p=structuredClone(a);[p[0].request_id,p[1].request_id]=[p[1].request_id,p[0].request_id];assert.equal(reviewPagination(['a','b'],a,p).matched,false);
 assert.throws(()=>reviewPagination(['a','a'],a,a));assert.throws(()=>reviewPagination(['a','b'],[{ids:[]}],a));
});
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';import os from 'node:os';import path from 'node:path';import {createHash} from 'node:crypto';import {spawnSync} from 'node:child_process';
test('CLI pins independent approved roster and separates mismatch from unavailable',()=>{
 const d=mkdtempSync(path.join(os.tmpdir(),'page-receipt-'));try{
  const expected=path.join(d,'expected.json'),transport=path.join(d,'transport.json'),consumer=path.join(d,'consumer.json');
  const text=JSON.stringify(['a','b']);writeFileSync(expected,text);writeFileSync(transport,JSON.stringify(a));writeFileSync(consumer,JSON.stringify(a));
  const pin=createHash('sha256').update(text).digest('hex'),run=p=>spawnSync(process.execPath,['page_request_receipt.mjs',expected,transport,consumer,p],{encoding:'utf8'});
  assert.equal(run(pin).status,0);
  writeFileSync(consumer,JSON.stringify(a.map(p=>({...p,request_id:null}))));
  assert.equal(run(pin).status,1);assert.equal(run('0'.repeat(64)).status,2);
 }finally{rmSync(d,{recursive:true,force:true})}
});
