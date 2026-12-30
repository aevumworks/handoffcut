"""Actual Pydantic generic model handoff: runtime and serialized field evidence."""
import itertools,json
from typing import Generic,TypeVar
import pydantic as p
from generic_handoff_receipt import assess,approved_projection

def classes(bound,policy):
    T=TypeVar("T",bound=bound);U=TypeVar("U",bound=bound)
    class Box(p.BaseModel,Generic[T],extra=policy):
        value:T
    class Labeled(Box[bound]):
        label:str
        trace_id:str
    class Shared(p.BaseModel,Generic[T]):
        box:Box[T]
    class Separate(p.BaseModel,Generic[U]):
        box:Box[U]
    return Labeled,{"shared":Shared,"separate":Separate,"shared_explicit":Shared[bound],"separate_explicit":Separate[bound]}

def replay():
    report={"pydantic":p.__version__,"groups":{}}
    for bound,policy in itertools.product((int,str),("ignore","allow","forbid")):
        Labeled,outer=classes(bound,policy)
        for name,cls in outer.items():
            counters={"cases":0,"rejected":0,"instance_preserved":0,"runtime_preserved":0,"default_wire_preserved":0,"duck_wire_preserved":0,"approved_wire_preserved":0}
            for i in range(4):
                expected={"value":i if bound is int else f"value-{i}","label":f"label-{i}","trace_id":f"trace-{i}"}
                original=Labeled(**expected)
                counters["cases"]+=1
                try:obj=cls.model_validate({"box":original})
                except p.ValidationError:
                    counters["rejected"]+=1;continue
                values=obj.box.model_dump(serialize_as_any=True)
                normal=obj.model_dump()["box"]
                duck=obj.model_dump(serialize_as_any=True)["box"]
                a=assess(expected,values,normal,obj.box is original)
                b=assess(expected,values,duck,obj.box is original)
                counters["instance_preserved"]+=a["same_instance"]
                counters["runtime_preserved"]+=a["runtime_preserved"]
                counters["default_wire_preserved"]+=a["wire_preserved"]
                counters["duck_wire_preserved"]+=b["wire_preserved"]
                try:selected=approved_projection(values,list(expected))
                except ValueError:selected=None
                counters["approved_wire_preserved"]+=assess(expected,values,selected,obj.box is original)["wire_preserved"]
            report["groups"][f"{bound.__name__}/{policy}/{name}"]=counters
    return report
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
