import { test } from 'node:test';
import assert from 'node:assert/strict';
import { reviewFactSpan, sha256Text } from '../fact-span-receipt.mjs';

const source = '😀 repeated\nrepeated';
const start = source.lastIndexOf('repeated');
const approved = {sourceSha256:sha256Text(source), start, end:start+8,
  spanSha256:sha256Text('repeated'), speaker:'A', mentionedAt:'2026-01-01T01:00:00Z'};

test('metadata alone cannot prove occurrence even for equal repeated text', () => {
  const m = {speaker:'A',mentionedAt:approved.mentionedAt};
  assert.deepEqual(reviewFactSpan(source,approved,m), {projectionMatches:true,anchorMatches:false,matched:false,anchorStatus:'missing'});
  const first = source.indexOf('repeated');
  assert.equal(reviewFactSpan(source,approved,{...m,sourceSha256:approved.sourceSha256,start:first,end:first+8}).matched,false);
  assert.equal(reviewFactSpan(source,approved,approved).matched,true);
});
test('wrong speaker, timestamp, or digest will not pass', () => {
  assert.equal(reviewFactSpan(source,approved,{...approved,speaker:'B'}).matched,false);
  assert.equal(reviewFactSpan(source,approved,{...approved,mentionedAt:'2026-01-01T07:00:00Z'}).matched,false);
  assert.throws(()=>reviewFactSpan(source+'x',approved,approved));
  assert.throws(()=>reviewFactSpan(source,{...approved,spanSha256:'0'.repeat(64)},approved));
});
test('ambiguous UTF-16 slices and partial anchor are refused', () => {
  assert.throws(()=>reviewFactSpan(source,{...approved,start:1,end:2},approved));
  assert.throws(()=>reviewFactSpan(source,approved,{speaker:'A',mentionedAt:approved.mentionedAt,start}));
  assert.throws(()=>reviewFactSpan('\uD800',approved,approved));
});
