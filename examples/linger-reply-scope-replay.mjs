/* Execute exact public terminal method with synthetic state adapters only. */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';
const source=fs.readFileSync(process.argv[2],'utf8');
if(crypto.createHash('sha256').update(source).digest('hex')!=='f6e05c0e72239178ee1278f124ebd616474c4f5da861507f04b4dbc834d90a53')throw Error('source pin');
const start=source.indexOf('  async #completedTerminal('),end=source.indexOf('\n  #reportTerminal(',start);
if(start<0||end<0)throw Error('method extent');
const method=source.slice(start,end);
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'linger-reply-fixture-'));
try{
 const file=path.join(dir,'fixture.ts');
 fs.writeFileSync(file,`const runFailure=(x)=>x;
 export class Fixture {
  #executionContextRef={kind:"meta"}; #state; #terminalRecoveryStop={signal:null};
  #logger={log(){}}; #runtimeType="fixture";
  constructor(state){this.#state=state;}
  invoke(replyDelivery,stopHook){return this.#completedTerminal("fixture-run","private fixture",replyDelivery,stopHook);}
 ${method}
 }`);
 const {Fixture}=await import(pathToFileURL(file));
 const c={run_id:'fixture-run',targets:['thread-A','thread-B']};
 const cp=path.join(dir,'contract.json'),op=path.join(dir,'observed.json');
 fs.writeFileSync(cp,JSON.stringify(c));
 const pin=crypto.createHash('sha256').update(fs.readFileSync(cp)).digest('hex');
 const final=(target,id)=>({target,id,kind:'final'});
 const ack=(target,id)=>({target,id,kind:'acknowledgment'});
 const scenarios=[
  ['both',[final('thread-A','1'),final('thread-B','2')],true,true,'matched'],
  ['parent_only',[final('parent','1')],true,true,'differs'],
  ['one_of_two',[final('thread-A','1')],true,true,'differs'],
  ['ack_other',[final('thread-A','1'),ack('thread-B','2')],true,true,'differs'],
  ['nothing',[],true,false,'differs'],
  ['incomplete',[final('thread-A','1')],false,true,'unverified'],
  ['lookup_failed',[final('thread-A','1')],false,null,'unverified']
 ];
 const rows=[];
 for(const [name,deliveries,complete,broad,expect] of scenarios){
  const fixture=new Fixture({hasLocalRunReplied:async()=>{if(broad===null)throw Error('fixture');return broad;}});
  const baseline=await fixture.invoke({replyUndelivered:false,replyNotSent:false,awaitingHuman:true,hasFailures:false,counts:()=>({deliveredMessageWrites:deliveries.length})},{replyConfirmed:false,blocked:true});
  fs.writeFileSync(op,JSON.stringify({run_id:c.run_id,complete,deliveries}));
  const p=spawnSync(process.env.PYTHON||'python',['-S','-B','destination_reply_receipt.py',cp,op,'--require-contract-sha256',pin],{encoding:'utf8'});
  const independent=JSON.parse(p.stdout);
  if(independent.status!==expect||p.status!==({matched:0,differs:1,unverified:2})[expect])throw Error(name);
  rows.push({case:name,baseline:baseline.type,independent:independent.status});
 }
 console.log(JSON.stringify({source_sha256:crypto.createHash('sha256').update(source).digest('hex'),cases:rows,full_run_loop:false,live_room:false}));
}finally{fs.rmSync(dir,{recursive:true,force:true});}
