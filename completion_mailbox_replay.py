"""Controlled same-process asyncio observer/receiver separation trial."""
import asyncio,itertools,json
from completion_mailbox import CompletionMailbox

async def scenario(capacity,count,outcome,when):
    b=CompletionMailbox(capacity); seen=[]; statuses=[]
    begin=asyncio.Event(); ready=asyncio.Event(); release=asyncio.Event(); observed=asyncio.Event()
    async def producer():
        await begin.wait()
        for i in range(count): await b.publish(str(i))
        ready.set()
        await release.wait()
        await b.finish(outcome)
    async def receiver():
        async for item in b.receive():
            seen.append(item)
    async def watcher():
        statuses.append(await b.wait_finished())
        observed.set()
    p=asyncio.create_task(producer());r=asyncio.create_task(receiver())
    w=asyncio.create_task(watcher())
    cancelled=None
    async def cancel_waiter():
        canceled=asyncio.create_task(b.wait_finished())
        await asyncio.sleep(0)
        canceled.cancel()
        await asyncio.gather(canceled,return_exceptions=True)
        return canceled.cancelled()
    if when=="before_publish":
        cancelled=await cancel_waiter()
    begin.set()
    await ready.wait()
    if when=="after_data":
        cancelled=await cancel_waiter()
    release.set()
    await observed.wait()
    if when=="after_terminal":
        done=asyncio.create_task(b.wait_finished())
        assert await done==outcome
        done.cancel()
        cancelled=done.cancelled()
    late=await b.wait_finished()
    await asyncio.gather(p,r,w)
    assert statuses==[outcome] and late==outcome
    assert seen==[("data",str(i)) for i in range(count)]+[("terminal",outcome)]
    assert cancelled == {"before_publish":True,"after_data":True,"after_terminal":False,"none":None}[when]
    return {"capacity":capacity,"count":count,"outcome":outcome,"cancel_phase":when,"cancelled":cancelled,"received":len(seen),"observed":late}
async def main():
    rows=[]
    for args in itertools.product((1,4),(0,1,10),("done","failed"),("before_publish","after_data","after_terminal","none")):
        rows.append(await asyncio.wait_for(scenario(*args),timeout=5))
    print(json.dumps({"cases":rows},indent=2))
if __name__=="__main__":asyncio.run(main())
