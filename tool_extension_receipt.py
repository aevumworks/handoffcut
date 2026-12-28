"""Independent scoped extension projection for bounded ChatCompletion chunks."""
import argparse
import hashlib
import json
from pathlib import Path
MAX_BYTES=4*1024*1024
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out
def token(v,depth=0):
    if depth>32:raise ValueError("value nesting")
    if v is None or type(v) in (str,bool):return
    if type(v) is int and abs(v)<=9007199254740991:return
    if type(v) is list:
        for item in v:token(item,depth+1)
    elif type(v) is dict:
        for k,u in v.items():
            if type(k) is not str:raise ValueError("object key")
            token(u,depth+1)
    else:raise ValueError("unsupported numeric/value type")
def digest(v):
    token(v)
    return hashlib.sha256(json.dumps(v,ensure_ascii=False,separators=(",",":"),sort_keys=True,allow_nan=False).encode()).hexdigest()
def uint(v):return type(v) is int and 0<=v<=1000000
def identity(v):return type(v) is str and 0<len(v)<=256
def extras(call,outer):
    if type(call) is not dict:raise ValueError("call")
    reserved={"id","type","index","function"} if outer else {"name","arguments"}
    return {k:digest(v) for k,v in call.items() if k not in reserved}
def project(chunks):
    if type(chunks) is not list or not 1<=len(chunks)<=4096:raise ValueError("chunks")
    slots={};closed=set()
    for chunk in chunks:
        if type(chunk) is not dict or type(chunk.get("choices")) is not list:raise ValueError("choices")
        for c in chunk["choices"]:
            if type(c) is not dict or not uint(c.get("index")) or type(c.get("delta")) is not dict:raise ValueError("choice")
            i=c["index"]
            calls=c["delta"].get("tool_calls",[])
            if type(calls) is not list:raise ValueError("calls")
            if calls and i in closed:raise ValueError("extension after terminal")
            for call in calls:
                if type(call) is not dict or not uint(call.get("index")) or type(call.get("function")) is not dict:raise ValueError("call index")
                slot=slots.setdefault((i,call["index"]),{"id":None,"outer":{},"function":{}})
                if "id" in call:
                    if not identity(call["id"]) or (slot["id"] is not None and slot["id"]!=call["id"]):raise ValueError("ambiguous slot id")
                    slot["id"]=call["id"]
                for scope,values in [("outer",extras(call,True)),("function",extras(call["function"],False))]:
                    for k,h in values.items():
                        if k in slot[scope] and slot[scope][k]!=h:raise ValueError("conflicting extension projection")
                        slot[scope][k]=h
            if c.get("finish_reason") is not None:closed.add(i)
    result={}
    for (i,_),slot in slots.items():
        if not identity(slot["id"]) or i not in closed or (i,slot["id"]) in result:raise ValueError("incomplete/ambiguous slot")
        result[(i,slot["id"])]=(slot["outer"],slot["function"])
    return result
def capture(final):
    if type(final) is not dict or type(final.get("choices")) is not list:raise ValueError("final")
    result={};choices=set()
    for c in final["choices"]:
        if type(c) is not dict or not uint(c.get("index")) or type(c.get("message")) is not dict:raise ValueError("choice")
        if c["index"] in choices:raise ValueError("duplicate final choice")
        choices.add(c["index"])
        calls=c["message"].get("tool_calls",[])
        if type(calls) is not list:raise ValueError("calls")
        for call in calls:
            if type(call) is not dict or not identity(call.get("id")) or type(call.get("function")) is not dict:raise ValueError("final call")
            k=(c["index"],call["id"])
            if k in result:raise ValueError("duplicate final slot")
            result[k]=(extras(call,True),extras(call["function"],False))
    return result
def review(chunks,final):
    a,b=project(chunks),capture(final)
    scopes={}
    for pos,label in enumerate(("outer","function")):
        missing=extra=changed=0
        for k in set(a)|set(b):
            e=a.get(k,({},{}))[pos];o=b.get(k,({},{}))[pos]
            missing+=len(set(e)-set(o));extra+=len(set(o)-set(e))
            changed+=sum(e[x]!=o[x] for x in set(e)&set(o))
        scopes[label]={"missing":missing,"extra":extra,"changed":changed}
    return {"matched":set(a)==set(b) and not any(v for x in scopes.values() for v in x.values()),"missing_slots":len(set(a)-set(b)),"extra_slots":len(set(b)-set(a)),**scopes}
def load(path):
    with Path(path).open("rb") as f:b=f.read(MAX_BYTES+1)
    if len(b)>MAX_BYTES:raise ValueError("input budget")
    return b,json.loads(b,object_pairs_hook=unique)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved_chunks");p.add_argument("observed_final");p.add_argument("--require-chunks-sha256",required=True);a=p.parse_args()
    try:
        raw,chunks=load(a.approved_chunks)
        if hashlib.sha256(raw).hexdigest()!=a.require_chunks_sha256:raise ValueError("pin")
        _,final=load(a.observed_final);r=review(chunks,final)
    except (OSError,UnicodeError,ValueError,RecursionError):p.exit(2,"extension evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
