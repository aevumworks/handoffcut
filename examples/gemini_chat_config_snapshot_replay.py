"""Real SDK sync/async chat mock controls after caller config changes."""
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
from unittest import mock
from google.genai import chats, models,types
from examples.gemini_chat_config_snapshot import prepare

# Reuse the pinned synthetic stream fixtures from the prior native trial.
spec=importlib.util.spec_from_file_location("fixtures",Path(__file__).with_name("gemini-chat-stream-preflight-replay.py"))
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)

def scenario(case,detached):
    cfg,default,api,streams,calls,requests=fixture.setup(case)
    snapshot,_=prepare(cfg)
    # The caller edits the original object after its preflight. The snapshot
    # is separate; the edit must not silently change fields used by SDK.
    if case=="disabled":cfg.automatic_function_calling.disable=False
    elif case=="zero":cfg.automatic_function_calling.maximum_remote_calls=10
    return cfg if not detached else snapshot,api,streams,calls,requests

def sync(case,detached):
    cfg,api,streams,calls,requests=scenario(case,detached)
    def fake(*a,**k):
        requests.append(1);return iter(streams.pop(0))
    chat=chats.Chat(modules=models.Models(api),model="fixture",config=cfg,history=[])
    with mock.patch.object(models.Models,"generate_content_stream",side_effect=fake):
        for _ in chat.send_message_stream("synthetic input",config=cfg):pass
    return {"case":case,"mode":"sync","detached":detached,"calls":calls,"requests":len(requests),"history":fixture.history_count(chat)}

async def asynchronous(case,detached):
    cfg,api,streams,calls,requests=scenario(case,detached)
    async def fake(*a,**k):
        requests.append(1)
        async def gen():
            for item in streams.pop(0):yield item
        return gen()
    chat=chats.AsyncChat(modules=models.AsyncModels(api),model="fixture",config=cfg,history=[])
    with mock.patch.object(models.AsyncModels,"generate_content_stream",side_effect=fake):
        async for _ in await chat.send_message_stream("synthetic input",config=cfg):pass
    return {"case":case,"mode":"async","detached":detached,"calls":calls,"requests":len(requests),"history":fixture.history_count(chat)}

async def replay():
    def offline(event,args):
        if event in {"socket.connect","socket.getaddrinfo"}:raise AssertionError("network forbidden")
    sys.addaudithook(offline)
    results=[]
    # Both mutations turn a compatible explicit configuration into the
    # conflict studied earlier; the input stream remains partial.
    for case in ("disabled","zero"):
        for detached in (False,True):
            results.append(sync(case,detached))
            results.append(await asynchronous(case,detached))
    for row in results:
        expected=["DEFAULT"]*3 if row["mode"]=="async" and not row["detached"] else []
        if row["calls"]!=expected:raise ValueError("mutation trial differs")
    full,*_=fixture.setup("complete")
    snapshot,receipt=prepare(full)
    if not receipt["matched"] or snapshot.tools[0] is not full.tools[0]:
        raise ValueError("complete configuration control")
    original_tool=snapshot.tools[0]
    full.tools.clear()
    if snapshot.tools!=[original_tool]:raise ValueError("roster alias")
    rejects=0
    invalid,*_=fixture.setup("partial")
    full,*_=fixture.setup("complete")
    full.temperature=1.0
    bound,*_=fixture.setup("complete")
    class Callable:
        def __call__(self)->str:return ""
    bound.tools=[Callable()]
    for candidate in (invalid,full,bound,{"tools":[]}):
        try:prepare(candidate)
        except ValueError:rejects+=1
        else:raise ValueError("invalid config accepted")
    return {"cases":results,"complete_snapshot_preserved":True,"invalid_configs_refused":rejects}
if __name__=="__main__":print(json.dumps(asyncio.run(replay()),sort_keys=True,indent=2))
