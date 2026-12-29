import os
os.environ["OPENAI_AGENTS_DISABLE_TRACING"]="1"
import asyncio,json,logging,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tool_text_encoding_receipt import inspect_output,review
from importlib.metadata import version
from websockets.asyncio.server import serve
from agents import function_tool
from agents.tracing import set_trace_provider
from agents.tracing.provider import DefaultTraceProvider
provider=DefaultTraceProvider();provider.set_disabled(True);set_trace_provider(provider)
from agents.realtime import RealtimeAgent,RealtimeRunner

logging.disable(logging.CRITICAL)
VALUES={"plain":"fixture","scalar_emoji":"A🐋B","literal_escape":r"A\ud83dB",
        "high_surrogate":"A"+chr(0xd83d)+"B","low_surrogate":"A"+chr(0xdc0b)+"B",
        "paired_code_units":"A"+chr(0xd83d)+chr(0xdc0b)+"B","cjk":"测试"}
SESSION={"type":"realtime","object":"realtime.session","id":"sess_fixture","model":"gpt-realtime"}
CALL={"id":"tool_fixture","type":"function_call","status":"completed","call_id":"call_fixture","name":"read_fixture","arguments":"{}"}

async def case(value):
    state={"executed":0,"received":[],"responses":0,"errors":0}
    @function_tool
    def read_fixture()->str:
        state["executed"]+=1
        return value

    async def server(ws):
        async def emit(kind,**fields):
            await ws.send(json.dumps({"type":kind,"event_id":"e",**fields}))
        await emit("session.created",session=SESSION)
        for_output=False
        async for raw in ws:
            event=json.loads(raw)
            if event["type"]=="session.update":
                await emit("session.updated",session=SESSION)
            elif event["type"]=="conversation.item.create" and event["item"]["type"]=="function_call_output":
                state["received"].append((event["item"]["call_id"],event["item"]["output"]))
                for_output=True
            elif event["type"]=="response.create":
                state["responses"]+=1
                item={"id":"message_fixture","type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":"fixture acknowledged"}]} if for_output else CALL
                response={"object":"realtime.response","id":"resp_"+item["id"],"output":[]}
                await emit("response.created",response={**response,"status":"in_progress"})
                await emit("response.output_item.done",response_id=response["id"],output_index=0,item=item)
                await emit("response.done",response={**response,"status":"completed","output":[item]})
    async with serve(server,"127.0.0.1",0) as s:
        port=s.sockets[0].getsockname()[1]
        agent=RealtimeAgent(name="fixture",tools=[read_fixture])
        async with await RealtimeRunner(agent).run(model_config={"url":f"ws://127.0.0.1:{port}","api_key":"offline-fixture","tracing_disabled":True}) as session:
            await session.send_message("Read the fictional text")
            try:
                async with asyncio.timeout(5):
                    async for event in session:
                        if event.type=="error":
                            state["errors"]+=1
                            break
                        if event.type=="history_added" and getattr(event.item,"role",None)=="assistant":
                            break
            except TimeoutError:
                state["timeout"]=True
    expected=inspect_output(value)
    exact=state["received"]==[("call_fixture",value)]
    if expected["sendable_utf8"]:
        if state["executed"]!=1 or not exact or state["responses"]!=2 or state["errors"]!=0:
            raise ValueError("valid scalar fixture failed")
        if not review("call_fixture",value,*state["received"][0])["matched"]:
            raise ValueError("receiver identity mismatch")
    elif state["executed"]!=1 or state["received"] or state["responses"]!=1 or state["errors"]!=1:
        raise ValueError("unexpected invalid-text transport evidence")
    return {"executed":state["executed"],"received_count":len(state["received"]),
            "exact_output":exact,"responses":state["responses"],"errors":state["errors"],
            "preflight_sendable":expected["sendable_utf8"],"surrogates":expected["surrogate_count"]}

async def main():
    result={}
    for label,v in VALUES.items():
        result[label]=await case(v)
    print(json.dumps({"sdk":version("openai-agents"),"cases":result},sort_keys=True))
if __name__=="__main__":
    asyncio.run(main())
