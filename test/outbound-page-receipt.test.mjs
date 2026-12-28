import test from "node:test";
import assert from "node:assert/strict";
import {admitOutboundPage,classifyOutboundPage} from "../outbound-page-receipt.mjs";
const page={room_id:"room",another_me_actor_id:"agent",human_actor_id:"human",latest_room_seq:3,has_more:true,items:[]};
test("empty projected page and valid event are unchanged",()=>{
  for(const p of [page,{...page,items:[{room_seq:2,event_type:"message_created"}]}]){
    assert.equal(admitOutboundPage(p),p);
    assert.deepEqual(classifyOutboundPage(p),{status:"shape_observed",advance_authorized:false});
  }
});
test("missing or malformed routing, watermark and event fields are unavailable",()=>{
  for(const p of [null,{}, {...page,room_id:""}, {...page,another_me_actor_id:null},
    {...page,latest_room_seq:"3"},{...page,latest_room_seq:2**53},{...page,has_more:1},
    {...page,items:null},{...page,items:[null]},{...page,items:[{room_seq:0,event_type:"message_created"}]},
    {...page,items:[{room_seq:3,event_type:"unknown"}]}]){
      assert.equal(admitOutboundPage(p),undefined);
      assert.equal(classifyOutboundPage(p).advance_authorized,false);
    }
});
