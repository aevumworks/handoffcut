import test from "node:test";
import assert from "node:assert/strict";
import {boundedTextPreview, reviewTextPreview} from "handoffcut/bounded-text-preview";

const fixtures = [
  "A🐋B","A测试B","Ae\u0301B","A👩‍💻B","A🇨🇳B","A✈️B","A👨‍👩‍👧‍👦B","A\r\nB","测试👩‍💻e\u0301🇨🇳🐋✈️"
];
test("exact longest grapheme prefix within UTF-8 and UTF-16 budgets",()=>{
  const seg=new Intl.Segmenter("und",{granularity:"grapheme"});
  let cases=0, naiveBroken=0;
  for(const text of fixtures){
    const prefixes=["",...Array.from(seg.segment(text),x=>text.slice(0,x.index+x.segment.length))];
    for(let units=0;units<=text.length+1;units++){
      if(!text.slice(0,units).isWellFormed())naiveBroken++;
      for(let bytes=0;bytes<=Buffer.byteLength(text)+1;bytes++){
        const result=boundedTextPreview(text,{maxUtf16:units,maxUtf8:bytes});
        const expected=prefixes.filter(p=>p.length<=units&&Buffer.byteLength(p)<=bytes).at(-1);
        assert.equal(result.preview,expected);
        assert(result.preview.isWellFormed());
        assert.equal(result.truncated,expected!==text);
        assert.equal(reviewTextPreview(text,result.preview,result.budget,result.sourceSha256).matched,true);
        cases++;
      }
    }
  }
  assert(cases>1000);assert(naiveBroken>0);
  console.log(JSON.stringify({cases,naiveInvalidScalarPrefixes:naiveBroken}));
});
test("replacement encoding can conflate invalid UTF16 and a real replacement character",()=>{
  const broken="A🐋B".slice(0,2), real="A\ufffd";
  assert(!broken.isWellFormed());
  assert.deepEqual(new TextEncoder().encode(broken),new TextEncoder().encode(real));
  assert.throws(()=>boundedTextPreview(broken,{maxUtf16:3,maxUtf8:8}));
  assert.throws(()=>reviewTextPreview("A🐋B",broken,{maxUtf16:2,maxUtf8:8},"wrong"));
  const valid=boundedTextPreview("A🐋B",{maxUtf16:2,maxUtf8:8});
  assert.equal(valid.preview,"A");
  assert.equal(reviewTextPreview("A🐋B",real,valid.budget,valid.sourceSha256).matched,false);
});
test("budget, source identity, partial-versus-full semantics",()=>{
  const budget={maxUtf16:1,maxUtf8:3}, source="甲乙";
  const p=boundedTextPreview(source,budget);
  assert.equal(p.preview,"甲");
  assert.equal(reviewTextPreview(source,p.preview,budget,p.sourceSha256).fullTextDelivered,false);
  assert.throws(()=>reviewTextPreview(source,p.preview,budget,"0".repeat(64)));
  assert.throws(()=>boundedTextPreview(source,{maxUtf16:1}));
  assert.throws(()=>boundedTextPreview(source,{maxUtf16:-1,maxUtf8:2}));
  assert.equal(boundedTextPreview(source,{maxUtf16:0,maxUtf8:0}).preview,"");
});
