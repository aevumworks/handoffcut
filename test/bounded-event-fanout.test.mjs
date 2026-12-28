import {test} from 'node:test';
import assert from 'node:assert/strict';
import {boundedEventFanout} from '../bounded-event-fanout.mjs';
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function fake(n=4,errorAt=-1){
    let i=0,returns=0;
    return {counts:()=>[i,returns],[Symbol.asyncIterator](){return {
        async next(){if(i===errorAt)throw new Error('source-error');return i<n?{done:false,value:{n:i++}}:{done:true};},
        async return(){returns++;return {done:true};}
    };}};
}
test('bounded lag, cancellation releases the other branch and isolation holds',async()=>{
    const source=fake(),fan=boundedEventFanout(source,{capacity:2}),[a,b]=fan.branches;
    let x=await a.next();x.value.n=42;assert.equal((await b.next()).value.n,0);
    assert.equal((await a.next()).value.n,1);assert.equal((await a.next()).value.n,2);
    const wait=a.next();await tick();
    assert.equal(fan.snapshot().producedEvents,3);assert.equal(fan.snapshot().queued[1],2);
    await b.return();assert.equal((await wait).value.n,3);
    assert.equal((await a.next()).done,true);assert.equal(fan.snapshot().maxQueued[1],2);
});
test('error drains prior buffered events before reporting failure',async()=>{
    const source=fake(4,2),fan=boundedEventFanout(source,{capacity:3}),[a,b]=fan.branches;
    assert.equal((await a.next()).value.n,0);assert.equal((await a.next()).value.n,1);
    await assert.rejects(a.next(),/source-error/);
    assert.equal((await b.next()).value.n,0);assert.equal((await b.next()).value.n,1);
    await assert.rejects(b.next(),/source-error/);await tick();
    assert.equal(source.counts()[1],1);
});
test('closing both before reserved pull avoids source reads and cleans once',async()=>{
    const source=fake(),[a,b]=boundedEventFanout(source).branches;
    const pending=a.next();const closed=Promise.all([a.return(),b.return()]);
    assert.equal((await pending).done,true);await closed;
    assert.deepEqual(source.counts(),[0,1]);await a.return();assert.deepEqual(source.counts(),[0,1]);
});
test('invalid capacity and overlapping branch reads are rejected',async()=>{
    assert.throws(()=>boundedEventFanout(fake(),{capacity:0}));
    const source=fake(),[a,b]=boundedEventFanout(source,{capacity:1}).branches;
    const p=a.next();await assert.rejects(a.next(),/concurrent next/);
    await p;await a.return();await b.return();
});
