"""Check ordered read/readline return values against an explicit in-memory source."""
import argparse,hashlib,json,re
from pathlib import Path

LIMIT=1024*1024
MAX_OPS=4096

def parse(plan):
    if type(plan) is not dict or set(plan)!={"mode","data","operations"}:raise ValueError("explicit read plan required")
    mode=plan["mode"];data=plan["data"];ops=plan["operations"]
    if mode not in ("text","bytes") or type(data) is not str or len(data.encode("utf-8"))>2*LIMIT:
        raise ValueError("bounded source required")
    if mode=="bytes":
        if not re.fullmatch(r"(?:[0-9a-f]{2})*",data):raise ValueError("canonical lowercase hex required")
        data=bytes.fromhex(data)
    if len(data)>LIMIT or type(ops) is not list or len(ops)>MAX_OPS:raise ValueError("source or operations too large")
    for op in ops:
        if type(op) is not list or len(op)!=2 or op[0] not in ("read","readline") or type(op[1]) is not int or not -1<=op[1]<=LIMIT:
            raise ValueError("read/readline with explicit bounded size or -1")
    return mode,data,ops

def expected(plan):
    mode,data,ops=parse(plan)
    cursor=0;rows=[]
    for method,size in ops:
        end=len(data) if size==-1 else min(len(data),cursor+size)
        if method=="readline":
            if mode=="bytes":
                n=data.find(b"\n",cursor,end)
                if n>=0:end=n+1
            else:
                # Text input under newline="" keeps CR, LF and CRLF bytes
                # decoded to characters; the size cap can divide CRLF.
                n=data.find("\n",cursor,end);r=data.find("\r",cursor,end)
                if r>=0 and (n<0 or r<n):
                    end=r+2 if r+1<end and data[r+1]=="\n" else r+1
                elif n>=0:end=n+1
        chunk=data[cursor:end];cursor=end
        rows.append(chunk.hex() if mode=="bytes" else chunk)
    return rows

def review(plan,actual):
    mode,_,ops=parse(plan);want=expected(plan)
    if type(actual) is not list or len(actual)>MAX_OPS:raise ValueError("ordered observed return values")
    for v in actual:
        if type(v) is not str or len(v.encode("utf-8"))>2*LIMIT or (mode=="bytes" and not re.fullmatch(r"(?:[0-9a-f]{2})*",v)):
            raise ValueError("bounded text or canonical byte hex")
    first=next((i for i,(a,b) in enumerate(zip(want,actual)) if a!=b),None)
    if first is None and len(actual)!=len(want):first=min(len(actual),len(want))
    return {"matched":first is None,"mode":mode,"expected_calls":len(ops),"observed_returns":len(actual),
            "first_difference":first,"expected_units":sum(len(v)//2 if mode=="bytes" else len(v) for v in want),
            "observed_units":sum(len(v)//2 if mode=="bytes" else len(v) for v in actual)}

def read(path):
    with path.open("rb") as f:raw=f.read(4*LIMIT+1)
    if len(raw)>4*LIMIT:raise ValueError("JSON byte limit")
    return raw

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON key")
        d[k]=v
    return d

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        raw=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan digest")
        result=review(json.loads(raw,object_pairs_hook=unique),json.loads(read(a.observed),object_pairs_hook=unique))
    except (ValueError,OSError,TypeError,RecursionError):return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
