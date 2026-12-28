import test from "node:test";
import assert from "node:assert/strict";
import {admitBindingRoster,classifyBindingRoster} from "../binding-roster-receipt.mjs";
test("unavailable evidence is not an empty roster",()=>{
  const active=["a","b"];
  for(const body of [{},{bindings:null},{bindings:""},{bindings:[null]},
      {bindings:[{enabled:true}]},{bindings:[{id:"a ",enabled:true}]},
      {bindings:[{id:"a",enabled:"true"}]},
      {bindings:[{id:"a",enabled:true},{id:"a",enabled:false}]}]){
    assert.equal(admitBindingRoster(body),undefined);
    assert.deepEqual(classifyBindingRoster(body,active),
      {status:"unavailable",inferred_absent:[],removal_authorized:false});
  }
  assert.deepEqual(classifyBindingRoster({bindings:[]},active),
    {status:"observed",inferred_absent:active,removal_authorized:false});
});
test("valid enabled and disabled identities remain distinct",()=>{
  const body={bindings:[{id:"a",enabled:true},{id:"b",enabled:false}]};
  assert.equal(admitBindingRoster(body),body.bindings);
  assert.deepEqual(classifyBindingRoster(body,["a","b"]),
    {status:"observed",inferred_absent:["b"],removal_authorized:false});
  assert.throws(()=>classifyBindingRoster(body,["a","a"]));
});
