"""Review complete pinned native mock cases without either SDK."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from poll_hint_policy_receipt import review
def raw(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def require(ok):
    if not ok:raise ValueError("unexpected poll policy evidence")
CASES={"increasing":([10,40,90],None),"decreasing":([90,40,10],None),
       "constant":([40,40,40],None),"explicit":([10,40,90],25)}
def check():
    rows=[];seen=set()
    for name in ("node","python"):
        for r in json.loads((ROOT/("openai-poll-hint-"+name+"-observed.json")).read_text()):
            ident=(name,r.get("async"),r["kind"],r["name"])
            require(ident not in seen);seen.add(ident)
            hints,explicit=CASES[r["name"]]
            require(r["hints"]==hints and r["explicit"]==explicit)
            if name=="node":
                require(all(x["requested"]==x["native"] for x in r["waits"]))
                waits=[x["native"] for x in r["waits"]]
            else:waits=r["waits_ms"]
            t={"complete":True,"terminal":"completed","hints_ms":hints,
               "waits_ms":waits,"custom_headers":r["requests"]}
            p={"mode":"fixed" if explicit is not None else "each-hint",
               "interval_ms":explicit,"fallback_ms":None if explicit is not None else 1000}
            pin=hashlib.sha256(raw(p)).hexdigest()
            result=review(raw(p),raw(t),pin)
            expected=name=="node" or r["name"] in ("constant","explicit")
            require(result["matched"]==expected and not result["polling_authorized"])
            rows.append((name,r.get("async"),r["kind"],r["name"],result["matched"]))
            for key,changed in [("complete",False),("waits_ms",waits[:-1]),("custom_headers",["55"]+t["custom_headers"][1:])]:
                altered=dict(t);altered[key]=changed
                require(not review(raw(p),raw(altered),pin)["matched"])
    expected={(name,async_mode,kind,case)
              for name,modes in (("node",[None]),("python",[False,True])) for async_mode in modes
              for kind in ("file","batch") for case in CASES}
    require(seen==expected)
    return {"native_traces":len(rows),"matched":sum(x[-1] for x in rows),"negative_controls":len(rows)*3,"rows":rows}
if __name__=="__main__":print(json.dumps(check(),indent=2))
