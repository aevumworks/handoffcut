import test from "node:test";
import assert from "node:assert/strict";
import {urlCitationSpan} from "../citation-span.mjs";

const span=(text,start,end)=>urlCitationSpan(text,{type:"url_citation",start_index:start,end_index:end});

test("exclusive code-point offsets map to original UTF-16 boundaries",()=>{
  const strs=["AB沪市Z","A🐋沪市Z","e\u0301🐋沪市Z","👩‍🔬沪市","甲乙沪市","a\u0301","𐐀👨‍👩‍👧‍👦"];
  for(const text of strs){
    const points=[...text];
    for(let a=0;a<points.length;a++)for(let b=a+1;b<=points.length;b++){
      const r=span(text,a,b);
      assert.equal(r.text,points.slice(a,b).join(""));
      assert.equal(text.slice(r.start_utf16,r.end_utf16),r.text);
      assert.equal(text.slice(0,r.start_utf16)+r.text+text.slice(r.end_utf16),text);
    }
  }
  assert.equal(span("👩‍🔬沪市",3,5).text,"沪市");
  // A code-point contract does not automatically require grapheme boundaries.
  assert.equal(span("e\u0301",1,2).text,"\u0301");
});

test("ambiguous or unsupported inputs are refused",()=>{
  for(const [text,start,end] of [["",0,1],["x",0,0],["x",0,2],["x",-1,1],
    ["x",0,.5],["x",0,Infinity],["x","0",1],["x",0,Number.MAX_SAFE_INTEGER+1],
    ["a\ud800",0,1],["\udc00",0,1]])assert.throws(()=>span(text,start,end));
  assert.throws(()=>urlCitationSpan("x",{type:"file_citation",start_index:0,end_index:1}));
});
