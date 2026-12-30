"""Verify synthetic turn receipts with the existing ordered roster checker."""
import hashlib,json,sys,collections,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from context_roster_receipt import review
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
def roster(markers):return json.dumps({"files":[{"path":m,"sha256":sha(m)} for m in markers]},separators=(",",":")).encode()
def check(rows,n):
    observed=collections.Counter()
    expected_cases=set(itertools.product((False,True),range(1<<n),itertools.permutations("ABC"[:n])))
    seen=set()
    for r in rows:
        order=tuple(r["order"])
        mask=r["mask"] if n==3 else int(r["compactA"])+2*int(r["compactB"])
        case=(r["serial"],mask,order)
        if case not in expected_cases or case in seen:raise ValueError("fixture case identity")
        seen.add(case)
        expected=[f"{tag}-{id}" for id in order for tag in ("turn","ack")]
        assert sorted(r["answers"][:n])==sorted("ack-"+i for i in order)
        assert r["receiver"][-1]=="observe"
        plan=roster(expected)
        # A later completion with a compaction item can discard earlier completed
        # synthetic turns. The serial control must preserve every admitted turn.
        want=r["serial"] or not any(mask&(1<<("ABC".index(i))) for i in order[1:])
        for stage,items in (("stored",r["stored"]),("receiver",r["receiver"][:-1])):
            result=review(plan,roster(items),hashlib.sha256(plan).hexdigest())
            assert result["matched"]==(items==expected)==want
            observed[("serial" if r["serial"] else "overlap",stage,"matched" if result["matched"] else "different")]+=1
    if seen!=expected_cases:raise ValueError("incomplete fixture")
    return {"cases":len(rows),"counts":{"-".join(k):v for k,v in observed.items()}}
if __name__=="__main__":
    print(json.dumps({"two":check(json.loads(Path(sys.argv[1]).read_text()),2),"three":check(json.loads(Path(sys.argv[2]).read_text()),3)},sort_keys=True,indent=2))
