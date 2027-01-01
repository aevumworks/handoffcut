"""Record actual read/readline calls and verify their sizes and returned values."""
import argparse,hashlib,io,json
from pathlib import Path
from file_read_trace_receipt import parse,expected,review,read,unique,LIMIT,MAX_OPS

class RecordedReader:
    """Explicitly limited recording wrapper; not a drop-in replacement for open()."""
    def __init__(self,handle,mode):
        if mode not in ("text","bytes"):raise ValueError("mode required")
        self._handle=handle;self._mode=mode;self._events=[];self._returned=0;self._invalid=False
    @classmethod
    def memory(cls,plan):
        mode,data,_=parse(plan)
        return cls(io.StringIO(data,newline="") if mode=="text" else io.BytesIO(data),mode)
    @property
    def events(self):
        if self._invalid:raise ValueError("unsupported call made; trace unavailable")
        return [dict(e) for e in self._events]
    def _call(self,method,size):
        if type(size) is not int or not -1<=size<=LIMIT or len(self._events)>=MAX_OPS:
            self._invalid=True
            raise ValueError("read call outside supported bound")
        event={"method":method,"size":size}
        try:
            value=getattr(self._handle,method)(size)
            if type(value) is not (str if self._mode=="text" else bytes):
                raise ValueError("reader returned a different type")
            self._returned+=len(value)
            if self._returned>LIMIT:raise ValueError("returned-unit budget")
        except Exception:
            self._events.append({**event,"status":"error"});raise
        self._events.append({**event,"status":"ok","value":value if self._mode=="text" else value.hex()})
        return value
    def read(self,size=-1):return self._call("read",size)
    def readline(self,size=-1):return self._call("readline",size)
    def close(self):self._handle.close()
    def __enter__(self):return self
    def __exit__(self,*_):self.close()

def review_calls(plan,events):
    mode,_,ops=parse(plan);want=expected(plan)
    if type(events) is not list or len(events)>MAX_OPS:raise ValueError("bounded event list")
    for e in events:
        if type(e) is not dict or e.get("method") not in ("read","readline") or type(e.get("size")) is not int or not -1<=e["size"]<=LIMIT:
            raise ValueError("invalid read call")
        if e.get("status")=="ok" and set(e)=={"method","size","status","value"}:
            # Reuse the existing return shape/admission checks; content is
            # compared independently against the approved operation below.
            review({"mode":mode,"data":"","operations":[]},[e["value"]])
        elif e.get("status")!="error" or set(e)!={"method","size","status"}:
            raise ValueError("invalid return event")
    first=None
    for i,(op,e,value) in enumerate(zip(ops,events,want)):
        if e["method"]!=op[0]:reason="method"
        elif e["size"]!=op[1]:reason="size"
        elif e["status"]!="ok":reason="error"
        elif e["value"]!=value:reason="return"
        else:continue
        first={"index":i,"field":reason};break
    if first is None and len(events)!=len(ops):
        first={"index":min(len(events),len(ops)),"field":"call_count"}
    return {"matched":first is None,"expected_calls":len(ops),"observed_calls":len(events),"first_difference":first}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("events",type=Path)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        raw=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin")
        result=review_calls(json.loads(raw,object_pairs_hook=unique),json.loads(read(a.events),object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,RecursionError):return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
