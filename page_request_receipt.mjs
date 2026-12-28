// Explicit cursor-page request provenance, for independently logged transport pages.
import {readFileSync,statSync} from "node:fs";
import {createHash} from "node:crypto";
import path from "node:path";
import {fileURLToPath} from "node:url";
const validId=x=>typeof x==='string'&&x.length>0&&x.length<=512;
function checkPages(pages){
 if(!Array.isArray(pages)||pages.length>1000)throw Error('invalid pages');
 let count=0;
 for(const p of pages){
  if(!p||!(p.after===null||validId(p.after))||!(p.request_id===null||validId(p.request_id))||typeof p.has_more!=='boolean'||!Array.isArray(p.ids)||p.ids.some(x=>!validId(x)))throw Error('invalid page');
  count+=p.ids.length;if(count>100000)throw Error('row budget');
 }
 return pages;
}
export function reviewPagination(expectedIds,transport,consumer){
 if(!Array.isArray(expectedIds)||expectedIds.length>100000||expectedIds.some(x=>!validId(x))||new Set(expectedIds).size!==expectedIds.length)throw Error('invalid approved ID roster');
 checkPages(transport);checkPages(consumer);
 const failures=[],requestIds=new Set(),received=[];
 if(!transport.length||transport.length!==consumer.length)failures.push('page_count');
 for(let i=0;i<transport.length;i++){
  const p=transport[i],c=consumer[i];
  const wantAfter=i===0?null:transport[i-1].ids.at(-1);
  if(p.after!==wantAfter||p.has_more!==(i<transport.length-1)||p.has_more&&!p.ids.length)failures.push('cursor_or_terminal:'+i);
  if(p.request_id===null||requestIds.has(p.request_id))failures.push('transport_request_id:'+i);
  else requestIds.add(p.request_id);
  for(const id of p.ids)received.push(id);
  if(!c||c.after!==p.after||c.request_id!==p.request_id||c.has_more!==p.has_more||JSON.stringify(c.ids)!==JSON.stringify(p.ids))failures.push('page_association:'+i);
 }
 if(JSON.stringify(received)!==JSON.stringify(expectedIds))failures.push('ordered_roster');
 return {matched:!failures.length,transport_pages:transport.length,consumer_pages:consumer.length,rows:received.length,failures};
}


function readBounded(p){const MAX=16*1024*1024;const st=statSync(p);if(!st.isFile()||st.size>MAX)throw Error('file budget');const b=readFileSync(p);if(b.length>MAX)throw Error('file budget');return b;}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 try{
  const [expected,transport,consumer,pin,...extra]=process.argv.slice(2);
  if(extra.length||!pin||!/^[0-9a-f]{64}$/.test(pin))throw Error('usage');
  const raw=readBounded(expected);
  if(createHash('sha256').update(raw).digest('hex')!==pin)throw Error('approved roster pin mismatch');
  const result=reviewPagination(JSON.parse(raw),JSON.parse(readBounded(transport)),JSON.parse(readBounded(consumer)));
  console.log(JSON.stringify(result,null,2));if(!result.matched)process.exitCode=1;
 }catch{console.error('Invalid or unavailable page evidence.');process.exitCode=2;}
}
