import asyncio,json,sys
from unittest import mock
from google.genai import chats,client as client_lib,models,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chat_stream_preflight import review
import importlib.metadata as md

def response(part,stop=False):
    return types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model",parts=[part]),finish_reason="STOP" if stop else None)])
def stream(kind):
    if kind=="partial":
        calls=[
          types.FunctionCall(name="record",will_continue=True),
          types.FunctionCall(name="record",will_continue=True,partial_args=[types.PartialArg(json_path="$.label",string_value="first",will_continue=True)]),
          types.FunctionCall(name="record",will_continue=False,partial_args=[types.PartialArg(json_path="$.label",string_value="-value")])]
        return [response(types.Part(function_call=c),i==2) for i,c in enumerate(calls)]
    if kind=="complete":
        return [response(types.Part(function_call=types.FunctionCall(name="record",args={"label":"first-value"})),True)]
    return [response(types.Part(text="done"),True)]

def setup(case):
    override=case.startswith("override-")
    case=case.removeprefix("override-")
    calls=[];requests=[]
    def record(label:str="DEFAULT")->str:
        calls.append(label)
        return "recorded:"+label
    cfg=types.GenerateContentConfig(tools=[record],
        tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(stream_function_call_arguments=case!="complete")),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True) if case=="disabled" else
           types.AutomaticFunctionCallingConfig(maximum_remote_calls=0) if case=="zero" else None)
    api=mock.MagicMock(spec=client_lib.BaseApiClient)
    api.vertexai=True;api._http_options=types.HttpOptions(headers={})
    streams=[stream("complete" if case=="complete" else "partial"),stream("final")]
    chat_cfg=cfg
    if override:
        chat_cfg=types.GenerateContentConfig(tools=[record],
            tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(stream_function_call_arguments=True)))
    return cfg,chat_cfg,api,streams,calls,requests

def history_count(chat):
    return sum(p.function_response is not None for c in chat.get_history() for p in c.parts or [])

def gate(cfg):
    afc=cfg.automatic_function_calling
    policy={"streamed_arguments":bool(cfg.tool_config.function_calling_config.stream_function_call_arguments),
            "afc_disabled":bool(afc and afc.disable),
            "max_remote_calls":afc.maximum_remote_calls if afc else None,
            "local_callable_tools":True}
    if not review(policy)["matched"]:
        raise ValueError("streamed arguments and local AFC conflict")

def run_sync(case,guarded):
    cfg,chat_cfg,api,streams,calls,requests=setup(case)
    def fake_stream(*args,**kw):
        requests.append("mock")
        return iter(streams.pop(0))
    chat=chats.Chat(modules=models.Models(api),model="fixture",config=chat_cfg,history=[])
    error=None
    try:
        if guarded:gate(cfg)
        with mock.patch.object(models.Models,"generate_content_stream",side_effect=fake_stream):
            for _ in chat.send_message_stream("synthetic input",config=cfg):pass
    except ValueError:error="ValueError"
    return {"mode":"sync","case":case,"guarded":guarded,"tool_calls":calls,"requests":len(requests),
            "history_responses":history_count(chat),"error":error}

async def run_async(case,guarded):
    cfg,chat_cfg,api,streams,calls,requests=setup(case)
    async def fake_stream(*args,**kw):
        requests.append("mock")
        async def gen():
            for item in streams.pop(0):yield item
        return gen()
    chat=chats.AsyncChat(modules=models.AsyncModels(api),model="fixture",config=chat_cfg,history=[])
    error=None
    try:
        if guarded:gate(cfg)
        with mock.patch.object(models.AsyncModels,"generate_content_stream",side_effect=fake_stream):
            async for _ in await chat.send_message_stream("synthetic input",config=cfg):pass
    except ValueError:error="ValueError"
    return {"mode":"async","case":case,"guarded":guarded,"tool_calls":calls,"requests":len(requests),
            "history_responses":history_count(chat),"error":error}
async def main():
    def offline(event,args):
        if event in {"socket.connect","socket.getaddrinfo"}:raise AssertionError("network forbidden")
    sys.addaudithook(offline)
    rows=[]
    for case in ("partial","disabled","zero","complete","override-disabled","override-zero","override-complete"):
        for guarded in (False,True):
            rows.append(run_sync(case,guarded))
            rows.append(await run_async(case,guarded))
    print(json.dumps({"sdk":md.version("google-genai"),"cases":rows},sort_keys=True,indent=2))
if __name__=="__main__":asyncio.run(main())
