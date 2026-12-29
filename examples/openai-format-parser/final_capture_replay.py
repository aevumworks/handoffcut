"""Capture actual projected native SDK result records, without remote calls."""
import asyncio
import json
import sys
from final_phase_replay import sync,asynchronous,offline

def capture(label,r,sent):
    assert len(sent)==1
    messages=[]
    for item in r.output:
        assert item.type=="message"
        messages.append(dict(type=item.type,id=item.id,phase=item.phase,status=item.status,role=item.role,
            content=[dict(type=p.type,text=p.text,parsed=p.parsed.model_dump(mode="json") if p.parsed is not None else None)
                     for p in item.content]))
    return dict(schema="final-phase-capture-v1",response_id=r.id,status=r.status,
                wire_format=sent[0]["text"]["format"],messages=messages)

async def main():
    sys.addaudithook(offline)
    out={}
    for label in ("single","comment-first","comment-last","two-finals","no-final","unmarked","duplicate-owner","incomplete-final","two-parts","two-commentary"):
        rows=[sync(label,False,capture),sync(label,True,capture),
              await asynchronous(label,False,capture),await asynchronous(label,True,capture)]
        assert rows[0]==rows[2] and rows[1]==rows[3]
        if label!="duplicate-owner":assert rows[0]==rows[1]
        out[label]=rows[0]
    print(json.dumps(out,sort_keys=True,separators=(",",":")))
if __name__=="__main__":asyncio.run(main())
