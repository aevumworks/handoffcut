"""Loopback-only test of abandoned OpenAI AsyncStream connection ownership."""
import asyncio
from contextlib import aclosing
import gc
import json
import weakref

import httpx2
import openai

CHUNK={"id":"fixture","object":"chat.completion.chunk","created":0,"model":"fixture",
       "choices":[{"index":0,"delta":{"content":"hi"},"finish_reason":None}]}

async def scenario(mode):
    writers=set()
    tasks=set()
    accepted=[]
    disconnected=set()
    first_disconnected_event=asyncio.Event()
    async def handler(reader,writer):
        task=asyncio.current_task()
        tasks.add(task)
        writers.add(writer)
        number=None
        try:
            header=await reader.readuntil(b"\r\n\r\n")
            length=next(int(line.split(b":",1)[1]) for line in header.split(b"\r\n") if line.lower().startswith(b"content-length:"))
            await reader.readexactly(length)
            number=len(accepted)+1
            accepted.append(number)
            data=b"data: "+json.dumps(CHUNK).encode()+b"\n\n"
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n"+b"%x\r\n%s\r\n"%(len(data),data))
            if mode=="terminal" or number>1:
                end=b"data: [DONE]\n\n"
                writer.write(b"%x\r\n%s\r\n0\r\n\r\n"%(len(end),end))
                await writer.drain()
            else:
                await writer.drain()
                await reader.read()
        except (asyncio.IncompleteReadError,ConnectionError):
            pass
        finally:
            if number is not None:disconnected.add(number)
            if number==1:first_disconnected_event.set()
            writer.close()
            try:await writer.wait_closed()
            except ConnectionError:pass
            writers.discard(writer)
            tasks.discard(task)
    server=await asyncio.start_server(handler,"127.0.0.1",0)
    port=server.sockets[0].getsockname()[1]
    transport=httpx2.AsyncClient(limits=httpx2.Limits(max_connections=1),timeout=1.0,trust_env=False)
    client=openai.AsyncOpenAI(api_key="local-fixture-no-secret",base_url=f"http://127.0.0.1:{port}/v1",http_client=transport,max_retries=0)
    refs=[]
    held=[]
    async def stream():
        s=await client.chat.completions.create(model="fixture",messages=[{"role":"user","content":"fixture"}],stream=True)
        refs.append(weakref.ref(s))
        return s
    async def wrapper():
        s=await stream()
        if mode in ("context","context_break_retained","context_aclosing_break"):
            async with s:
                async for item in s:yield item
        elif mode=="finally_wrapper":
            try:
                async for item in s:yield item
            finally:
                await s.close()
        else:
            async for item in s:yield item
    async def cancel_first():
        waiting=asyncio.Event()
        blocker=asyncio.Event()
        async def wait_after_token(s):
            await anext(s)
            waiting.set()
            if mode.startswith("cancel_read"):
                await anext(s)
            else:
                await blocker.wait()
        async def consume():
            s=await stream()
            if mode.endswith("_context"):
                async with s:
                    await wait_after_token(s)
            else:
                await wait_after_token(s)
        task=asyncio.create_task(consume())
        try:
            await asyncio.wait_for(waiting.wait(),2)
        finally:
            task.cancel()
            try:await task
            except asyncio.CancelledError:pass
            else:raise AssertionError("consumer did not propagate cancellation")
    async def first():
        if mode.startswith("cancel_"):
            await cancel_first()
        elif mode=="explicit":
            s=await stream()
            await anext(s)
            await s.close()
        else:
            gen=wrapper()
            if mode=="terminal":
                assert len([x async for x in gen])==1
            elif mode=="context_break_retained":
                held.append(gen)
                async for item in gen:break
            elif mode=="context_aclosing_break":
                async with aclosing(gen):
                    async for item in gen:break
            else:
                await anext(gen)
                await gen.aclose()
    async def probe():
        try:
            s=await stream()
            async with s:
                assert len([x async for x in s])==1
            return "ok"
        except openai.APITimeoutError as e:
            return type(e.__cause__).__name__
    old=gc.isenabled()
    gc.collect();gc.disable()
    try:
        await first()
        # Allow pending asynchronous generator finalizers to run; no forced GC.
        if mode in ("abandoned_wrapper","cancel_downstream","context_break_retained"):
            await asyncio.sleep(0.1)
        else:
            await asyncio.wait_for(first_disconnected_event.wait(),2)
            await asyncio.sleep(0)
        retained=refs[0]() is not None
        first_disconnected=1 in disconnected
        before=await probe()
        before_count=len(accepted)
        if held:
            await held.pop().aclose()
            await asyncio.wait_for(first_disconnected_event.wait(),2)
            recovered=await probe()
            assert recovered=="ok"
        else:
            recovered=None
        gc.collect()
        await asyncio.wait_for(first_disconnected_event.wait(),2)
        await asyncio.sleep(0)
        after=await probe()
        return {"mode":mode,"original_stream_retained":retained,"first_socket_disconnected_before_probe":first_disconnected,
                "probe_before_gc":before,"accepted_requests_before_gc":before_count,"probe_after_gc":after,
                **({"probe_after_explicit_wrapper_close":recovered} if recovered is not None else {})}
    finally:
        for gen in held:await gen.aclose()
        gc.collect()
        if old:gc.enable()
        await client.close()
        server.close();await server.wait_closed()
        for w in list(writers):w.close()
        if tasks:await asyncio.gather(*list(tasks),return_exceptions=True)

async def main():
    results=[await scenario(mode) for mode in ("abandoned_wrapper","context","explicit","terminal","cancel_read","cancel_read_context","cancel_downstream","cancel_downstream_context","context_break_retained","context_aclosing_break","finally_wrapper")]
    print(json.dumps({"openai":openai.__version__,"httpx2":httpx2.__version__,"results":results},sort_keys=True))
if __name__=="__main__":asyncio.run(main())
