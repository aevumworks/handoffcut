"""Independently assess the pinned observed native source runs, not actual deletion."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]))
from cleanup_preview_receipt import review
def raw(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
EXPECTED={
    "disabled":(True,[]),"short_age":(True,[]),"zero_count":(True,[]),"negative_count":(True,[]),
    "malformed_age_count":(True,[]),"missing_method":(True,[]),"bad_min_default":(True,[]),
    "valid_age":(False,[["directory","session-old"],["file","old.txt"]]),
    "valid_count":(False,[["file","old.txt"]]),
    "valid_short_age_with_min":(False,[["directory","session-old"],["file","old.txt"],["file","older.txt"]])}
def require(ok):
    if not ok:raise ValueError("unexpected comparison")
def main():
    rows=[];controls=0
    for version in ("baseline","upstream"):
        data=json.loads((ROOT/(version+"-observed.json")).read_text())
        seen=set()
        for r in data:
            key=r["name"];require(key not in seen);seen.add(key)
            disabled,expected=EXPECTED[key]
            p={"scope_id":version+"."+key,"disabled":disabled,"approved_actions":expected}
            t={"scope_id":version+"."+key,"complete":True,"disabled":r["tool"]["disabled"],
               "actions":r["toolActions"],"failed":r["tool"]["failed"],"reported_count":r["tool"]["deleted"]}
            d=hashlib.sha256(raw(p)).hexdigest()
            out=review(raw(p),raw(t),d)
            want=version=="upstream" or key=="disabled" or not disabled
            require(out["matches"]==want and not out["deletion_authorized"])
            require(r["session"]["disabled"]==disabled)
            rows.append({"version":version,"name":key,"matches":out["matches"],"extra":out["extra"],"checks":out["checks"]})
            for altered in (dict(t,complete=False),dict(t,scope_id="wrong"),
                            dict(t,actions=[["file","unexpected"]]+t["actions"]),
                            dict(t,reported_count=len(t["actions"])+1)):
                require(not review(raw(p),raw(altered),d)["matches"]);controls+=1
        require(seen==set(EXPECTED))
    return {"rows":rows,"negative_controls":controls,"actual_deletions":0}
if __name__=="__main__":print(json.dumps(main(),indent=2))
