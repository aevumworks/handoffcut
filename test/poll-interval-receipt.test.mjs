import test from "node:test";
import assert from "node:assert/strict";
import {observePollInterval} from "../poll-interval-receipt.mjs";
test("overflow and explicit zero have distinct evidence",()=>{
  for(const x of ["Infinity","2147483648","2592000000"]){
    const r=observePollInterval({requested:x,native_ms:1,forwarded:x});
    assert.equal(r.overflow_to_minimum,true);assert.equal(r.explicit_overflow_forwarded,true);
    assert.equal(r.polling_authorized,false);
  }
  const zero=observePollInterval({requested:"0",native_ms:1,forwarded:"0"});
  assert.equal(zero.overflow_to_minimum,false);assert.equal(zero.zero_requested,true);
  const fallback=observePollInterval({requested:"7",native_ms:7,forwarded:null});
  assert.equal(fallback.overflow_to_minimum,false);
});
test("invalid observations fail closed",()=>{
  for(const x of [{requested:" 7",native_ms:7,forwarded:null},{requested:"7",native_ms:0,forwarded:null},{requested:"7",native_ms:7,forwarded:1}])assert.throws(()=>observePollInterval(x));
});
