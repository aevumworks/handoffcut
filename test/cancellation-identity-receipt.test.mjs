import assert from "node:assert/strict";
import {test} from "node:test";
import {observeCancellation} from "../cancellation-identity-receipt.mjs";
class A extends Error{}; class B extends Error{};
test("known class identity and exact signal reason are both required",()=>{
 const ctl=new AbortController(),reason={fixture:1};ctl.abort(reason);
 const o={signal:ctl.signal,knownAbortClasses:[A,B],coverageComplete:true,dispatchCount:0};
 const err=new B();Object.defineProperty(err,"cause",{value:reason});
 assert.equal(observeCancellation(err,o).kind,"observed_pre_dispatch_cancel");
 assert.equal(observeCancellation(err,{...o,knownAbortClasses:[A]}).kind,"unclassified");
 const nameOnly=new Error();nameOnly.name="B";nameOnly.cause=reason;
 assert.equal(observeCancellation(nameOnly,o).kind,"unclassified");
 const wrong=new B();wrong.cause={fixture:1};
 assert.equal(observeCancellation(wrong,o).kind,"unclassified");
 assert.equal(observeCancellation(err,{...o,signal:new AbortController().signal}).kind,"unclassified");
});
test("cause accessor is not called; admitted transport observation is separate",()=>{
 const ctl=new AbortController();ctl.abort("fixture");
 const o={signal:ctl.signal,knownAbortClasses:[A,B],coverageComplete:true,dispatchCount:0};
 const err=new A();let invoked=false;Object.defineProperty(err,"cause",{get(){invoked=true;return "fixture";}});
 assert.equal(observeCancellation(err,o).kind,"unclassified");assert.equal(invoked,false);
 const actual=new A();actual.cause="fixture";
 assert.equal(observeCancellation(actual,{...o,coverageComplete:false}).kind,"capture_incomplete");
 assert.equal(observeCancellation(actual,{...o,dispatchCount:1}).kind,"cancel_with_dispatch_observed");
 assert.equal(observeCancellation(actual,o).retry_authorized,false);
 assert.throws(()=>observeCancellation(actual,{...o,dispatchCount:-1}));
});
