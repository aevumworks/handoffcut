import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import OpenAI from "openai";
import {reviewCitationSlots} from "../citation-slot-receipt.mjs";

const text="A🐋沪市Z";
const contract=Array.from({length:3},(_,i)=>({
  item_id:i<2?"item_A":"item_B",output_index:i<2?0:1,content_index:i<2?i:0,text,
  annotations:[{type:"url_citation",start_index:2,end_index:4,title:"Fictional source",url:"https://example.invalid/"+i}],
}));
const base=[];
for(const p of contract){
  const {item_id,output_index,content_index}=p;
  const common={item_id,output_index,content_index};
  base.push({type:"response.content_part.added",...common,part:{type:"output_text",text:"",annotations:[],logprobs:[]}});
  base.push({type:"response.output_text.delta",...common,delta:p.text,logprobs:[]});
  base.push({type:"response.output_text.annotation.added",...common,annotation_index:0,annotation:p.annotations[0]});
  base.push({type:"response.content_part.done",...common,part:{type:"output_text",text:p.text,annotations:p.annotations,logprobs:[]}});
}
const live=e=>e.type==="response.output_text.annotation.added"&&e.item_id==="item_A"&&e.content_index===1;
const done=e=>e.type==="response.content_part.done"&&e.item_id==="item_A"&&e.content_index===1;
const wrong=e=>({...e,annotation:{...e.annotation,url:"https://example.invalid/wrong"}});
const scenarios=[
  ["intact",base,"matches","matches"],
  ["live_missing",base.filter(e=>!live(e)),"different","matches"],
  ["live_wrong",base.map(e=>live(e)?wrong(e):e),"different","matches"],
  ["both_missing",base.filter(e=>!live(e)).map(e=>done(e)?{...e,part:{...e.part,annotations:[]}}:e),"different","different"],
  ["snapshot_missing",base.filter(e=>!done(e)),"matches","unknown"],
  ["identical_repeat",base.flatMap(e=>live(e)?[e,e]:[e]),"matches","matches"],
  ["conflicting_repeat",base.flatMap(e=>live(e)?[e,wrong(e)]:[e]),"different","matches"],
  ["null_live",base.map(e=>live(e)?{...e,annotation:null}:e),"unknown","matches"],
  ["conflicting_snapshot",base.flatMap(e=>done(e)?[e,{...e,part:{...e.part,annotations:[]}}]:[e]),"matches","different"],
];
const reports=[];
for(const [name,supplied,liveStatus,finalStatus] of scenarios){
  const events=supplied.map((e,sequence_number)=>({...e,sequence_number}));
  const wire=new TextEncoder().encode(events.map(e=>"event: "+e.type+"\ndata: "+JSON.stringify(e)+"\n\n").join(""));
  let requests=0;
  const sdk=new OpenAI({apiKey:"offline-fixture",baseURL:"https://offline.invalid/v1",maxRetries:0,
    fetch:async(request)=>{
      assert.ok(String(request.url??request).startsWith("https://offline.invalid/v1/"));requests++;
      let pos=0;
      return new Response(new ReadableStream({pull(c){
        if(pos>=wire.length){c.close();return;}c.enqueue(wire.slice(pos,pos+7));pos+=7;
      }}),{status:200,headers:{"content-type":"text/event-stream"}});
    }});
  const collected=[];
  for await(const e of await sdk.responses.create({model:"fictional",input:"fictional",stream:true}))collected.push(e);
  assert.equal(requests,1);assert.deepEqual(collected,events);
  const r=reviewCitationSlots(contract,collected);
  assert.equal(r.live.status,liveStatus);assert.equal(r.final_parts.status,finalStatus);
  // Compare already collected records in reverse; this is not transport reorder validation.
  assert.deepEqual(r,reviewCitationSlots(contract,[...collected].reverse()));
  const global=new Map(collected.filter(e=>e.type==="response.output_text.annotation.added").map(e=>[e.annotation_index,e.annotation]));
  assert.equal(global.size,1);
  assert.equal(collected.filter(e=>e.type==="response.output_text.delta").length,3);
  reports.push({name,global_annotation_index_slots:global.size,...r});
}
const version=JSON.parse(readFileSync(new URL("./package.json",import.meta.resolve("openai")),"utf8")).version;
console.log(JSON.stringify({sdk:version,controls:reports},null,2));
