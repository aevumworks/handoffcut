"""Stage fictional native A2A streams before invoking the actual task store."""
import asyncio,json,random
from importlib.metadata import version
from a2a_artifact_stream_native import PLAN,cases,p,TaskManager,InMemoryTaskStore,ServerCallContext
from a2a_artifact_stage import stage,Rejected

FLAT=dict(task_id=PLAN["task_id"],context_id=PLAN["context_id"],artifacts={a:[s for ch in chunks for s in ch] for a,chunks in PLAN["artifacts"].items()})

def varied(seed):
    rng=random.Random(seed);lists={}
    for a,parts in FLAT["artifacts"].items():
        events=[];start=0
        while start<len(parts):
            end=rng.randint(start+1,len(parts))
            events.append(dict(task_id="task",context_id="context",artifact_id=a,append=start>0,last_chunk=end==len(parts),parts=parts[start:end]))
            start=end
        lists[a]=events
    output=[]
    while any(lists.values()):
        a=rng.choice([a for a,es in lists.items() if es]);output.append(lists[a].pop(0))
    return output

async def run():
    rows=[]
    for label,events,wanted in list(cases())+[(f"regroup-{i}",varied(i),True) for i in range(72)]:
        c=ServerCallContext();store=InMemoryTaskStore()
        m=TaskManager(store,c,"task","context",None)
        # Construct the real protobuf event messages and capture their projected fields.
        native=[]
        for e in events:
            a=p.Artifact(artifact_id=e["artifact_id"])
            for text in e["parts"]:a.parts.add(text=text)
            native.append(p.TaskArtifactUpdateEvent(task_id=e["task_id"],context_id=e["context_id"],artifact=a,append=e["append"],last_chunk=e["last_chunk"]))
        wire=[dict(task_id=e.task_id,context_id=e.context_id,artifact_id=e.artifact.artifact_id,append=e.append,last_chunk=e.last_chunk,parts=[part.text for part in e.artifact.parts]) for e in native]
        saved=0
        try:result=stage(FLAT,iter(wire))
        except Rejected:result=None
        if result is not None:
            for e in native:await m.save_task_event(e);saved+=1
        t=await store.get("task",c)
        snapshot={a.artifact_id:[x.text for x in a.parts] for a in t.artifacts} if t else None
        assert (result is not None)==wanted
        assert (snapshot==FLAT["artifacts"] if wanted else snapshot is None and not saved)
        rows.append(dict(case=label,events=len(events),accepted=wanted,native_saves=saved,snapshot_matches=snapshot==FLAT["artifacts"],store_empty=snapshot is None))
    return dict(sdk=version("a2a-sdk"),observations=rows)
if __name__=="__main__":print(json.dumps(asyncio.run(run()),sort_keys=True,separators=(",",":")))
