import test from "node:test";
import assert from "node:assert/strict";
import {reviewBufferedBody} from "../buffered-body-receipt.mjs";

test("independent body completion is distinct from SDK settlement and retry authority",()=>{
 const h="a".repeat(64);
 const row={reader:"complete",digest:h,transportAborted:false,sdk:"rejected"};
 assert.equal(reviewBufferedBody(h,row).settlement,"body-matches-sdk-rejected");
 assert.equal(reviewBufferedBody(h,row).retry_authorized,false);
 assert.equal(reviewBufferedBody(h,{...row,digest:"b".repeat(64)}).settlement,"body-differs");
 assert.equal(reviewBufferedBody(h,{...row,reader:"failed",digest:null}).settlement,"reader-failed");
 assert.throws(()=>reviewBufferedBody(h,{...row,digest:null}));
 assert.throws(()=>reviewBufferedBody(h,{...row,reader:"failed"}));
});
