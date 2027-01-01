"""Compare parsed Python source structure without executing either source."""
import ast
import hashlib

def diff(a,b,path="root"):
    if type(a) is not type(b):
        return {"path":path,"expected_type":type(a).__name__,"actual_type":type(b).__name__}
    if isinstance(a,ast.AST):
        for name in a._fields:
            found=diff(getattr(a,name),getattr(b,name),path+"."+name)
            if found:return found
    elif isinstance(a,list):
        if len(a)!=len(b):return {"path":path,"expected_length":len(a),"actual_length":len(b)}
        for i,(x,y) in enumerate(zip(a,b)):
            found=diff(x,y,path+f"[{i}]")
            if found:return found
    elif a!=b:return {"path":path,"value_changed":True}
    return None

def review(source,delivery):
    if type(source) is not bytes or type(delivery) is not bytes or max(len(source),len(delivery))>1024*1024:
        raise ValueError("bounded Python source bytes required")
    a=ast.parse(source,type_comments=True)
    b=ast.parse(delivery,type_comments=True)
    first=diff(a,b)
    return {"source_sha256":hashlib.sha256(source).hexdigest(),
            "delivery_sha256":hashlib.sha256(delivery).hexdigest(),
            "matched":first is None,"first_difference":first}

def read(path):
    with path.open("rb") as f: raw=f.read(1024*1024+1)
    if len(raw)>1024*1024:raise ValueError("source too large")
    return raw

def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path)
    p.add_argument("--require-source-sha256",required=True);a=p.parse_args()
    try:
        source=read(a.approved)
        if hashlib.sha256(source).hexdigest()!=a.require_source_sha256:raise ValueError("approved source digest")
        received=read(a.received)
        result=review(source,received)
    except (OSError,ValueError,TypeError,SyntaxError,RecursionError,MemoryError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])

if __name__=="__main__":raise SystemExit(main())
