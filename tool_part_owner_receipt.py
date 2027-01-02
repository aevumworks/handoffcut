"""Check direct text-part occurrence and explicit function-response group ownership."""
import argparse, hashlib, json
from pathlib import Path

def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate JSON key")
        result[k]=v
    return result

def review(plan,contents):
    if type(plan) is not dict or set(plan)!={"response_ids","texts"}:
        raise ValueError("explicit approved group and direct text roster required")
    ids,texts=plan["response_ids"],plan["texts"]
    for values in (ids,texts):
        if type(values) is not list or not 1<=len(values)<=128 or any(type(v) is not str or not 1<=len(v)<=4096 for v in values) or len(set(values))!=len(values) or any(any(0xd800<=ord(c)<=0xdfff for c in v) for v in values):
            raise ValueError("unique bounded identifiers and text")
    if type(contents) is not list or len(contents)>4096:raise ValueError("bounded contents")
    owners=[];seen_ids=[];occ={t:[] for t in texts}
    for i,c in enumerate(contents):
        if type(c) is not dict or c.get("role") not in ("user","model") or type(c.get("parts")) is not list:
            raise ValueError("explicit role and parts")
        local=[]
        for j,p in enumerate(c["parts"]):
            if type(p) is not dict:raise ValueError("part object")
            fr=p.get("function_response")
            if fr is not None:
                if type(fr) is not dict:raise ValueError("function response object")
                local.append(fr.get("id"))
                if fr.get("id") in ids:seen_ids.append(fr["id"])
            if type(p.get("text")) is str and p["text"] in occ:
                occ[p["text"]].append([i,j])
        if c["role"]=="user" and local==ids:
            owners.append(i)
    if len(owners)!=1 or sorted(seen_ids)!=sorted(ids):
        return {"matched":False,"reason":"ambiguous or missing response group","owner":None,"parts":[]}
    owner=owners[0]
    rows=[{"text_sha256":hashlib.sha256(t.encode("utf-8")).hexdigest(),"occurrences":occ[t],
           "matched":len(occ[t])==1 and occ[t][0][0]==owner} for t in texts]
    ordered=all(r["matched"] for r in rows) and [r["occurrences"][0][1] for r in rows]==sorted(r["occurrences"][0][1] for r in rows)
    return {"matched":ordered,"owner":owner,"parts":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("contents",type=Path);p.add_argument("--plan-sha256",required=True);a=p.parse_args()
    try:
        if any(x.stat().st_size>8*1024*1024 for x in (a.plan,a.contents)):raise ValueError("input budget")
        raw=a.plan.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("plan pin")
        result=review(json.loads(raw,object_pairs_hook=unique),json.loads(a.contents.read_bytes(),object_pairs_hook=unique))
    except (ValueError,TypeError,OSError,RecursionError,OverflowError):
        print('{"status":"unavailable"}');return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])

if __name__=="__main__":raise SystemExit(main())
