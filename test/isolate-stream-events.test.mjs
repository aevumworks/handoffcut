import {test} from 'node:test';
import assert from 'node:assert/strict';
import {isolateEvents} from '../isolate-stream-events.mjs';
function fake({value,error,cleanupError}={}){
    let starts=0,returns=0;
    return {counts:()=>[starts,returns],[Symbol.asyncIterator](){return {
        async next(){starts++;if(error)throw error;return {done:false,value};},
        async return(){returns++;if(cleanupError)throw cleanupError;return {done:true};}
    };}};
}
test('event copy is separate and preserves explicit null and undefined',async()=>{
    const value={a:{text:'fixture',nullValue:null,undefinedValue:undefined}};
    const f=fake({value});const branch=isolateEvents(f);
    const result=await branch.next();result.value.a.text='changed';
    assert.equal(value.a.text,'fixture');assert.equal(result.value.a.nullValue,null);
    assert.equal(Object.hasOwn(result.value.a,'undefinedValue'),true);
    await branch.return();assert.deepEqual(f.counts(),[1,1]);
});
test('cancel before first read, idempotently, forwards return',async()=>{
    const f=fake({value:{}});const branch=isolateEvents(f);
    await Promise.all([branch.return(),branch.return()]);
    assert.deepEqual(f.counts(),[0,1]);assert.equal((await branch.next()).done,true);
});
test('serialization or source failures release branch without masking original',async()=>{
    const f=fake({value:{functionValue:()=>{}},cleanupError:new Error('cleanup')});
    await assert.rejects(isolateEvents(f).next(),{name:'DataCloneError'});
    assert.deepEqual(f.counts(),[1,1]);
    const original=new Error('read');
    const g=fake({error:original,cleanupError:new Error('cleanup')});
    await assert.rejects(isolateEvents(g).next(),e=>e===original);
    assert.deepEqual(g.counts(),[1,1]);
});
