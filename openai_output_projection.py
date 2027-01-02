"""Project persisted SDK model dumps back to an independently approved raw output list."""
import argparse,copy,hashlib,json
from decimal import Decimal
from pathlib import Path
from a2a_value_receipt import differences

def project(approved,dump):
    if type(approved) is not list or type(dump) is not list or not 1<=len(approved)==len(dump)<=128:
        raise ValueError("ordered bounded output roster")
    candidate=copy.deepcopy(dump)
    for raw,item in zip(approved,candidate):
        if type(raw) is not dict or type(item) is not dict or raw.get("type")!=item.get("type"):
            raise ValueError("output kind mismatch")
        kind=raw["type"]
        if kind=="message":
            parts=raw.get("content");current=item.get("content")
            if type(parts) is not list or type(current) is not list or not 1<=len(parts)==len(current)<=128:
                raise ValueError("content roster")
            for wanted,part in zip(parts,current):
                if type(wanted) is not dict or type(part) is not dict or wanted.get("type")!=part.get("type"):
                    raise ValueError("part mismatch")
                if wanted["type"]=="output_text":
                    if "parsed" in wanted:raise ValueError("ambiguous raw parsed field")
                    part.pop("parsed",None)
                elif wanted["type"]!="refusal":raise ValueError("unsupported part")
        elif kind=="function_call":
            if "parsed_arguments" in raw or "async_" in raw:raise ValueError("ambiguous raw local field")
            item.pop("parsed_arguments",None)
            if "async_" in item:
                if "async" not in raw:raise ValueError("unexpected alias")
                local=item.pop("async_")
                if "async" in item and differences(local,item["async"]):raise ValueError("conflicting alias")
                item["async"]=local
        else:raise ValueError("unsupported output kind")
    if differences(approved,candidate):raise ValueError("projection differs from approved raw output")
    return candidate

def load(path,pin=None):
    with Path(path).open("rb") as f:b=f.read(4*1024*1024+1)
    if len(b)>4*1024*1024 or (pin is not None and hashlib.sha256(b).hexdigest()!=pin):raise ValueError("budget or pin")
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    def bad(_):raise ValueError("nonfinite JSON")
    # Preserve original number tokens semantically in the independent comparison.
    return json.loads(b,object_pairs_hook=pairs,parse_constant=bad,parse_float=Decimal)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("dump",type=Path);p.add_argument("--sha256",required=True);a=p.parse_args()
    try:
        raw=load(a.approved,a.sha256);d=load(a.dump);candidate=project(raw,d)
        # This entry point is a read-only receipt, not a reserializer of decimals.
        r=dict(accepted=True,items=len(candidate))
    except (ValueError,TypeError,KeyError,OSError):
        print(json.dumps({"accepted":False,"error":"invalid, unapproved or ambiguous output"}));return 2
    print(json.dumps(r));return 0
if __name__=="__main__":raise SystemExit(main())
