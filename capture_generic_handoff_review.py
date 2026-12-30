"""Actual synthetic generic handoff traces, no private data or network."""
import argparse,json
import pydantic as p
from generic_handoff_replay import classes
from generic_handoff_receipt import approved_projection
from generic_handoff_review import decode,read,sha,roster
def capture(raw,route):
    rows=[]
    for r in roster(decode(raw)["cases"]).values():
        Labeled,outer=classes(int,r["policy"])
        want=r["approved"]
        original=Labeled(**want,trace_id="synthetic-unapproved")
        row={"id":r["id"],"accepted":False,"same_instance":False,"observed":None,"wire":None}
        try:obj=outer[r["outer"]].model_validate({"box":original})
        except p.ValidationError:
            rows.append(row);continue
        values=obj.box.model_dump(serialize_as_any=True)
        row.update(accepted=True,same_instance=obj.box is original,observed={k:values[k] for k in want if k in values})
        if route=="default":row["wire"]=obj.model_dump()["box"]
        elif route=="duck":row["wire"]=obj.model_dump(serialize_as_any=True)["box"]
        elif route=="approved":
            try:row["wire"]=approved_projection(values,list(want))
            except ValueError:pass
        else:raise ValueError("unsupported route")
        rows.append(row)
    return {"schema":"generic-handoff-trace-v1","plan_sha256":sha(raw),"cases":rows}
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("plan");parser.add_argument("route",choices=("default","duck","approved"));a=parser.parse_args()
    print(json.dumps(capture(read(a.plan),a.route),sort_keys=True,indent=2))
