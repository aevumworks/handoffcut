import OpenAI from 'openai';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {reviewPagination} from '../page_request_receipt.mjs';
const version=JSON.parse(readFileSync(new URL('./package.json',import.meta.resolve('openai')),'utf8')).version;
assert.equal(version,'7.82.1');
const expected=['file-1','file-2','file-3','file-4','file-5'];
const rows=[];
for(const mode of ['automatic','manual','missing_header','repeated_header','swapped_association']){
 const transport=[],consumer=[];
 const client=new OpenAI({apiKey:'offline-fixture',baseURL:'https://offline.invalid/v1',maxRetries:0,fetch:async(req)=>{
  const after=new URL(req instanceof Request?req.url:req).searchParams.get('after');
  const groups=[expected.slice(0,2),expected.slice(2,4),expected.slice(4)];
  const index=after===null?0:after==='file-2'?1:after==='file-4'?2:-1;
  assert.ok(index>=0);assert.equal(index,transport.length);
  const ids=groups[index],has_more=index<2,request_id=mode==='missing_header'&&index===1?null:mode==='repeated_header'&&index===1?'req-1':`req-${index+1}`;
  transport.push({after,ids,has_more,request_id});
  const headers={'content-type':'application/json'};if(request_id!==null)headers['x-request-id']=request_id;
  return new Response(JSON.stringify({object:'list',data:ids.map(id=>({id})),has_more}),{headers});
 }});
 if(mode==='automatic'){
  const {data:first,request_id}=await client.files.list({limit:2}).withResponse();
  let after=null,i=0;
  for await(const page of first.iterPages()){
   assert.equal(page._request_id,undefined);
   const ids=page.data.map(x=>x.id);consumer.push({after,ids,has_more:page.hasNextPage(),request_id:i===0?request_id:null});
   after=ids.at(-1);i++;
  }
 }else{
  let after=null;
  do{
   const {data:page,request_id}=await client.files.list({limit:2,...(after===null?{}:{after})}).withResponse();
   const ids=page.data.map(x=>x.id);consumer.push({after,ids,has_more:page.hasNextPage(),request_id:request_id??null});
   after=ids.at(-1);
  }while(consumer.at(-1).has_more);
  if(mode==='swapped_association')[consumer[0].request_id,consumer[1].request_id]=[consumer[1].request_id,consumer[0].request_id];
 }
 const r=reviewPagination(expected,transport,consumer);
 rows.push({mode,exact_items:JSON.stringify(consumer.flatMap(p=>p.ids))===JSON.stringify(expected),receipt:r});
}
assert.deepEqual(rows.map(x=>x.receipt.matched),[false,true,false,false,false]);assert.ok(rows.every(x=>x.exact_items));
console.log(JSON.stringify({version,rows},null,2));
