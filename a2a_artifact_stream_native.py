"""Actual SDK TaskManager and in-memory task store; fictional events, no provider."""
import asyncio,copy,json
from importlib.metadata import version
from a2a.server.tasks.task_manager import TaskManager
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
from a2a.server.context import ServerCallContext
from a2a.types import a2a_pb2 as p
from a2a_artifact_stream_receipt import review

PLAN=dict(task_id="task",context_id="context",artifacts={"a":[["alpha",""],["一"],["omega"]],"b":[["beta"],["end"]]})

def event(a,n):
    return dict(task_id="task",context_id="context",artifact_id=a,append=n>0,last_chunk=n==len(PLAN["artifacts"][a])-1,parts=PLAN["artifacts"][a][n])

def cases():
    base=[event("a",0),event("b",0),event("a",1),event("b",1),event("a",2)]
    yield "normal-interleaved",base,True
    yield "normal-contiguous",[base[i] for i in [0,2,4,1,3]],True
    for idx in range(len(base)):
        for flag in ("append","last_chunk"):
            x=copy.deepcopy(base);x[idx][flag]=not x[idx][flag];yield f"{flag}-{idx}",x,False
    yield "missing-terminal",base[:-1],False
    yield "duplicate-middle",base[:3]+[base[2]]+base[3:],False
    yield "after-last",base+[event("a",1)],False
    yield "reorder",base[:2]+[base[4],base[3],base[2]],False
    x=copy.deepcopy(base);x[2]["task_id"]="other";yield "wrong-task",x,False
    x=copy.deepcopy(base);x[2]["context_id"]="other";yield "wrong-context",x,False
    x=copy.deepcopy(base);x[2]["parts"]=["changed"];yield "wrong-text",x,False
    x=copy.deepcopy(base);x[0]["parts"]=["alpha"];yield "lost-empty-part",x,False
    yield "missing-artifact",[base[i] for i in [0,2,4]],False
    x=copy.deepcopy(base);x.append(dict(event("b",0),artifact_id="c"));yield "unexpected-artifact",x,False

async def run():
    rows=[]
    for label,events,wanted in cases():
        c=ServerCallContext();store=InMemoryTaskStore()
        manager=TaskManager(store,c,"task","context",None)
        error=None
        for e in events:
            a=p.Artifact(artifact_id=e["artifact_id"])
            for s in e["parts"]:a.parts.add(text=s)
            msg=p.TaskArtifactUpdateEvent(task_id=e["task_id"],context_id=e["context_id"],artifact=a,append=e["append"],last_chunk=e["last_chunk"])
            try:await manager.save_task_event(msg)
            except Exception as exc:error=type(exc).__name__;break
        t=await store.get("task",c)
        snapshot={a.artifact_id:[part.text for part in a.parts] for a in t.artifacts} if t else {}
        capture=dict(events=events,snapshot=snapshot)
        r=review(PLAN,capture);assert r["accepted"]==wanted
        rows.append(dict(case=label,native_error=error,capture=capture,report=r))
    return dict(sdk=version("a2a-sdk"),plan=PLAN,observations=rows)
if __name__=="__main__":print(json.dumps(asyncio.run(run()),sort_keys=True,separators=(",",":"),ensure_ascii=True))
