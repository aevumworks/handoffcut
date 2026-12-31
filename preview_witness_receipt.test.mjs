import test from 'node:test';
import assert from 'node:assert/strict';
import {reviewPreview,sourceDigest} from './preview_witness_receipt.mjs';
test('witness retention distinct from budget and source validity',()=>{
 const source='前文\r\n蓝鲸 confirmed',base={source,sourceSha256:sourceDigest(source),witness:'蓝鲸',maxCodeUnits:6};
 assert.equal(reviewPreview({...base,preview:'蓝鲸'}).status,'present');
 assert.equal(reviewPreview({...base,preview:'前文'}).status,'absent');
 assert.equal(reviewPreview({...base,preview:'蓝鲸 confirmed'}).withinDeclaredBudget,false);
 assert.equal(reviewPreview({...base,witness:'not present',preview:'not present'}).status,'unavailable');
 const repeated='蓝鲸 蓝鲸';
 assert.equal(reviewPreview({...base,source:repeated,sourceSha256:sourceDigest(repeated),preview:'蓝鲸'}).status,'unavailable');
 assert.throws(()=>reviewPreview({...base,sourceSha256:'0'.repeat(64),preview:'蓝鲸'}));
});
