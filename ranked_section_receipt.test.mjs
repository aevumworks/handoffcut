import test from 'node:test';
import assert from 'node:assert/strict';
import {reviewRankedSections} from './ranked_section_receipt.mjs';
const p={sourceIds:['a','b','c','d','e'],rankedIds:['e','c','a'],previewId:'e',cap:3};
test('display order independent of ranked selection',()=>{
 assert.equal(reviewRankedSections({...p,selectedIds:['a','c','e']}).matches,true);
 assert.equal(reviewRankedSections({...p,selectedIds:['a','b','c']}).previewIncluded,false);
 assert.deepEqual(reviewRankedSections({...p,selectedIds:['a','b','c']}).missingRanked,['e']);
 assert.equal(reviewRankedSections({...p,selectedIds:['a','c','e','d']}).overCap,true);
 assert.equal(reviewRankedSections({...p,selectedIds:['a','e','e']}).duplicate,true);
 assert.deepEqual(reviewRankedSections({...p,selectedIds:['a','e','x']}).unknown,['x']);
 assert.throws(()=>reviewRankedSections({...p,previewId:'x',selectedIds:['a']}));
});
