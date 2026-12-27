import test from "node:test";
import assert from "node:assert/strict";
import {reviewCitationSlots} from "../citation-slot-receipt.mjs";

const parts=[
  {item_id:"a",output_index:0,content_index:0,text:"A🐋沪市",annotations:[{type:"url_citation",start_index:2,end_index:4,title:"A",url:"https://example.invalid/a"}]},
  {item_id:"a",output_index:0,content_index:1,text:"A🐋沪市",annotations:[{type:"url_citation",start_index:2,end_index:4,title:"B",url:"https://example.invalid/b"}]},
];
const keys=p=>({item_id:p.item_id,output_index:p.output_index,content_index:p.content_index});
const live=p=>({type:"response.output_text.annotation.added",...keys(p),annotation_index:0,annotation:p.annotations[0]});
const done=p=>({type:"response.content_part.done",...keys(p),part:{type:"output_text",text:p.text,annotations:p.annotations}});
const events=parts.flatMap(p=>[live(p),done(p)]);
test("scope slots to item and content part, compare observations independently",()=>{
  const r=reviewCitationSlots(parts,events);
  assert.equal(r.live.matched,2);assert.equal(r.final_parts.matched,2);
  assert.deepEqual(r,reviewCitationSlots(parts,[...events].reverse()));
  const missing=reviewCitationSlots(parts,events.slice(0,2));
  assert.equal(missing.live.missing,1);assert.equal(missing.final_parts.unknown,1);
  assert.equal(missing.final_parts.status,"unknown");
  const late=reviewCitationSlots(parts,events.filter(e=>e!==events[2]));
  assert.equal(late.live.status,"different");assert.equal(late.final_parts.status,"matches");
  const wrong=reviewCitationSlots(parts,[...events,{...events[2],annotation:parts[0].annotations[0]}]);
  assert.equal(wrong.live.conflicting,1);
  const nullOnly=reviewCitationSlots(parts,events.map(e=>e===events[2]?{...e,annotation:null}:e));
  assert.equal(nullOnly.live.status,"unknown");assert.equal(nullOnly.null_annotation_records,1);
  const diff=reviewCitationSlots(parts,events.map(e=>e===events[3]?{...e,part:{...e.part,text:"Z🐋沪市"}}:e));
  assert.equal(diff.final_parts.text_mismatch,1);assert.equal(diff.final_parts.status,"different");
  const extra=reviewCitationSlots(parts,[...events,{...events[2],annotation_index:1}]);
  assert.equal(extra.live.extra,1);
  const snapshotConflict=reviewCitationSlots(parts,[...events,{...events[3],part:{...events[3].part,annotations:[]}}]);
  assert.equal(snapshotConflict.conflicting_part_snapshots,1);
});
test("reject mismatched item identity, duplicate contract, unsupported annotations",()=>{
  for(const e of [{...events[0],output_index:1},{...events[0],item_id:"b"},
                  {...events[0],annotation_index:-1},{...events[0],annotation:{type:"file_citation"}}])
    assert.throws(()=>reviewCitationSlots(parts,[e]));
  assert.throws(()=>reviewCitationSlots([...parts,parts[0]],events));
  assert.throws(()=>reviewCitationSlots([parts[0],{...parts[1],item_id:"b"}],events));
});
