"""Actual SDK reconnect/send behavior with deterministic fake WebSocket transports."""
import asyncio,json,logging,itertools,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import openai,websockets
from openai.resources.responses.responses import AsyncResponsesConnection
from websockets.exceptions import ConnectionClosedError
from websockets.frames import Close
from websocket_send_receipt import review


def disconnect():return ConnectionClosedError(Close(1012,'synthetic'),None)

async def scenario(fail_at,delivery):
    approved=['q1','q2','q3','later'];admitted=[];attempts=[];peer=[];handshake=asyncio.Event();release=asyncio.Event();generations=[]
    class Socket:
        def __init__(self,generation):self.generation=generation;self.writes=0
        async def send(self,data):
            self.writes+=1;ident=json.loads(data)['input']
            # Only a fictional in-memory peer records receipt before/after the write failure.
            if self.generation==1 and self.writes==fail_at:
                if delivery=='after_peer':peer.append(ident)
                attempts.append({'id':ident,'generation':self.generation,'state':'uncertain'});raise disconnect()
            peer.append(ident);attempts.append({'id':ident,'generation':self.generation,'state':'returned'})
        async def close(self,**kwargs):pass
    async def make_ws(_query,_headers):
        generation=len(generations)+1;generations.append(generation)
        if generation==1:handshake.set();await release.wait()
        return Socket(generation)
    con=AsyncResponsesConnection(Socket(0),make_ws=make_ws,on_reconnecting=lambda _:None,max_retries=2,initial_delay=0,max_delay=0)
    task=asyncio.create_task(con._reconnect(disconnect()))
    try:
        await handshake.wait()
        for ident in approved[:-1]:
            await con.send({'type':'response.create','model':'synthetic','input':ident});admitted.append(ident)
        assert attempts==[] # admission returns before any socket transmission
        release.set();assert await task
        await con.send({'type':'response.create','model':'synthetic','input':'later'});admitted.append('later')
        assert not con._send_queue.has_pending_or_flushing
        receipt=review(approved,admitted,attempts,peer)
        return {'admitted':admitted,'attempts':attempts,'peer_received':peer,'reconnect_generations':generations,'receipt':receipt}
    finally:
        release.set()
        if not task.done():task.cancel();await asyncio.gather(task,return_exceptions=True)
        await con.close()

async def run():
    logging.disable(logging.CRITICAL)
    counts=Counter();examples={}
    for repeat in range(3):
        for pos,delivery in [(None,'control'),*itertools.product((1,2,3),('before_peer','after_peer'))]:
            result=await asyncio.wait_for(scenario(pos,delivery),timeout=5)
            assert len(result['admitted'])==4 and len(result['attempts'])==4
            if pos is None:assert result['receipt']['matched'] and result['reconnect_generations']==[1]
            else:
                assert result['reconnect_generations']==[1,2]
                assert result['receipt']['matched']==(delivery=='after_peer')
                assert sum(x['state']=='uncertain' for x in result['attempts'])==1
            mode=delivery;counts[mode+'/trials']+=1;counts[mode+'/admitted']+=len(result['admitted']);counts[mode+'/peer']+=len(result['peer_received']);counts[mode+'/uncertain_writes']+=sum(x['state']=='uncertain' for x in result['attempts'])
            if pos==2 or pos is None:examples.setdefault(mode,result)
    return {'openai':openai.__version__,'websockets':websockets.__version__,'transport':'fictional_in_memory','counts':dict(counts),'examples':examples}
if __name__=='__main__':print(json.dumps(asyncio.run(run()),sort_keys=True,indent=2))
