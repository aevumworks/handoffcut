// Offline native SDK transport; no real API request or provider response.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import OpenAI from "openai";
import {urlCitationSpan} from "../citation-span.mjs";

import {citationFixtures} from "./citation-span-fixtures.mjs";
const fixtures = citationFixtures.map(f=>({...f}));
const events = [];
let sequence = 0;
for (let i=0;i<fixtures.length;i++) {
  const f=fixtures[i];
  // Several different parts intentionally reuse annotation ordinal zero.
  const common={item_id:i<3?"item_A":"item_B",output_index:i<3?0:1,content_index:i<3?i:i-3};
  f.key=JSON.stringify([common.item_id,common.output_index,common.content_index,0]);
  f.annotation={type:"url_citation",start_index:f.start,end_index:f.end,
                title:"Fictional source",url:"https://example.invalid/"+i};
  events.push({type:"response.content_part.added",sequence_number:sequence++,...common,
               part:{type:"output_text",text:"",annotations:[],logprobs:[]}});
  for(const scalar of f.text)events.push({type:"response.output_text.delta",sequence_number:sequence++,...common,delta:scalar,logprobs:[]});
  events.push({type:"response.output_text.annotation.added",sequence_number:sequence++,...common,
               annotation_index:0,annotation:f.annotation});
  events.push({type:"response.content_part.done",sequence_number:sequence++,...common,
               part:{type:"output_text",text:f.text,annotations:[f.annotation],logprobs:[]}});
}
const wire=new TextEncoder().encode(events.map(e=>"event: "+e.type+"\ndata: "+JSON.stringify(e)+"\n\n").join(""));
const cases=[];
for(const width of [1,7,4096]) {
  let requests=0;
  const sdk=new OpenAI({apiKey:"offline-fixture",baseURL:"https://offline.invalid/v1",maxRetries:0,
    fetch:async (request)=>{
      assert.ok(String(request.url??request).startsWith("https://offline.invalid/v1/"));
      requests++;
      let pos=0;
      return new Response(new ReadableStream({
        pull(controller){
          if(pos>=wire.length){controller.close();return;}
          controller.enqueue(wire.slice(pos,pos+width));pos+=width;
        }
      }),{status:200,headers:{"content-type":"text/event-stream"}});
    }});
  const stream=await sdk.responses.create({model:"fictional",input:"fictional",stream:true});
  const received=[];
  for await(const event of stream)received.push(event);
  assert.equal(requests,1);
  assert.deepEqual(received,events);
  const text=new Map(), annotations=new Map(), final=new Map();
  const key=e=>JSON.stringify([e.item_id,e.output_index,e.content_index,0]);
  for(const e of received) {
    const k=key(e);
    if(e.type==="response.content_part.added")text.set(k,"");
    if(e.type==="response.output_text.delta")text.set(k,text.get(k)+e.delta);
    if(e.type==="response.output_text.annotation.added") {
      assert.equal(e.annotation_index,0);
      annotations.set(k,e.annotation);
    }
    if(e.type==="response.content_part.done")final.set(k,e.part);
  }
  assert.equal(annotations.size,fixtures.length);
  for(const f of fixtures) {
    const original=text.get(f.key), a=annotations.get(f.key), snapshot=final.get(f.key);
    assert.equal(original,f.text);assert.deepEqual(a,f.annotation);
    assert.equal(snapshot.text,original);assert.deepEqual(snapshot.annotations,[a]);
    const correct=urlCitationSpan(original,a);
    assert.equal(correct.text,"沪市");
    assert.equal(correct.text,[...original].slice(f.start,f.end).join(""));
    const direct=original.slice(f.start,f.end);
    const normalized=[...original.normalize("NFC")].slice(f.start,f.end).join("");
    cases.push({width,name:f.name,original_text_matches:true,annotation_matches:true,
                snapshot_matches:true,correct_span:correct.text,direct_utf16_span:direct,
                normalized_codepoint_span:normalized,utf16_bounds:[correct.start_utf16,correct.end_utf16]});
  }
}
assert.equal(cases.filter(x=>x.direct_utf16_span!=="沪市").length,9);
assert.equal(cases.filter(x=>x.normalized_codepoint_span!=="沪市").length,3);
const version=JSON.parse(readFileSync(new URL("./package.json",import.meta.resolve("openai")),"utf8")).version;
console.log(JSON.stringify({sdk:version,fixture_count:fixtures.length,wire_chunk_widths:[1,7,4096],
  native_events_per_replay:events.length,cases},null,2));
