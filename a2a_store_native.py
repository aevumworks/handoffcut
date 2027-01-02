import asyncio,json
from importlib.metadata import version
from sqlalchemy.ext.asyncio import create_async_engine
from a2a.server.tasks.database_task_store import DatabaseTaskStore
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
from a2a.server.context import ServerCallContext
from a2a.types import a2a_pb2 as p
from google.protobuf.json_format import ParseDict,MessageToDict
TRANSITIONS=[(1,True),(0,False),(True,1),(False,0),(2,True),(True,False),(1,2),(True,"true")]
FIELDS=["metadata","artifact","history","status"]
def task(i,field,v):
    t=p.Task(id=f"demo-{i}",context_id="demo")
    t.status.state=p.TASK_STATE_WORKING
    if field=="metadata": d=t.metadata
    elif field=="artifact": d=t.artifacts.add(artifact_id="a").parts.add().data
    elif field=="history": d=t.history.add(message_id="m").parts.add().data
    else: d=t.status.message.parts.add().data
    ParseDict({"nested":{"flag":v}},d)
    return t
def val(t,field):
    if field=="metadata": d=t.metadata
    elif field=="artifact": d=t.artifacts[0].parts[0].data
    elif field=="history": d=t.history[0].parts[0].data
    else: d=t.status.message.parts[0].data
    return MessageToDict(d)["nested"]["flag"]
async def main():
    engine=create_async_engine("sqlite+aiosqlite:///:memory:")
    c=ServerCallContext()
    db=DatabaseTaskStore(engine)
    mem=InMemoryTaskStore()
    rows=[]
    try:
        for field in FIELDS:
            for a,b in TRANSITIONS:
                i=len(rows)
                for store in [db,mem]:
                    await store.save(task(i,field,a),c)
                    await store.save(task(i,field,b),c)
                rows.append(dict(field=field,before=a,wanted=b,database=val(await db.get(f"demo-{i}",c),field),memory=val(await mem.get(f"demo-{i}",c),field)))
    finally: await engine.dispose()
    print(json.dumps(dict(sdk=version("a2a-sdk"),sqlalchemy=version("sqlalchemy"),rows=rows),indent=2,sort_keys=True))
asyncio.run(main())
