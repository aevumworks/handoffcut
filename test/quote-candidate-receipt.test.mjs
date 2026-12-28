import test from "node:test";
import assert from "node:assert/strict";
import { quoteCandidates } from "../quote-candidate-receipt.mjs";
const c=(id,body,attachments=[])=>({id,body,attachments});

test("exact and partial candidates do not authorize an attachment",()=>{
  const r=quoteCandidates("ready",[c("one","invoice ready"),c("two","ready")]);
  assert.equal(r.status,"ambiguous");
  assert.deepEqual(r.candidates,[{id:"one",kind:"partial"},{id:"two",kind:"exact"}]);
  assert.equal(r.identity_verified,false);
  assert.equal(r.attachment_authorized,false);
});
test("visible uniqueness is advisory only",()=>{
  const r=quoteCandidates("ready",[c("one","ready"),c("two","later")]);
  assert.equal(r.status,"unique_in_window");
  assert.equal(r.identity_verified,false);
  assert.equal(r.attachment_authorized,false);
  assert.equal(quoteCandidates("",[c("a","")]).status,"no_candidate");
  assert.equal(quoteCandidates("ready",[c("a","later")]).status,"no_candidate");
});
test("attachment and body collisions retain both identities",()=>{
  const r=quoteCandidates("report.pdf",[c("a","attached",["report.pdf"]),c("b","report.pdf")]);
  assert.equal(r.status,"ambiguous");
});
test("duplicate identity, oversized window or malformed observation refuses",()=>{
  assert.throws(()=>quoteCandidates("x",[c("a","x"),c("a","x")]));
  assert.throws(()=>quoteCandidates("x",Array.from({length:1001},(_,i)=>c(String(i),"x"))));
  assert.throws(()=>quoteCandidates("x",[{id:"x",body:"x",attachments:[null]}]));
  assert.throws(()=>quoteCandidates("x".repeat(50001),[]));
});
