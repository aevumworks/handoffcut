import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {review} from './serialized-stream-receipt.mjs';

test('captured top-level stream mode and fixture pin',()=>{
 const raw=readFileSync(new URL('./serialized-stream-observed.json',import.meta.url));
 assert.equal(createHash('sha256').update(raw).digest('hex'),'6c7519ce72293b01bdfd1e6b0e164e9494f613c5d2ed51e947ad19e94b70e8c6');
 const data=JSON.parse(raw);assert.equal(data.sdk,'7.83.0');assert.equal(data.rows.length,10);
 for(const r of data.rows){assert.deepEqual(review(r.encoded,r.parserMode),r.receipt);assert(r.receipt.matched);}
 const before=data.rows.find(r=>r.name==='nested-hook-before');
 const after=data.rows.find(r=>r.name==='nested-hook-after');
 assert.equal(before.initialBoolean,false); assert.equal(before.parserMode,true);
 assert.equal(after.initialBoolean,false); assert.equal(after.parserMode,false);
});
test('wrong parser mode and non-object evidence',()=>{
 assert.equal(review('{"messages":[{"stream":true}]}',true).matched,false);
 assert.equal(review('{"stream":true}',false).matched,false);
 assert.equal(review('{"stream":null}',false).matched,true);
 assert.throws(()=>review('[]',false));assert.throws(()=>review('{',false));
});
