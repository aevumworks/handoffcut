"""Use the existing exact context roster receipt at publisher, store and receiver."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from context_roster_receipt import review,sha

paths=["memories/MEMORY.md","memories/memory_summary.md","memories/skills/fixture.md"]
wanted={"files":[{"path":p,"sha256":sha(b"synthetic-violet-marker\n")} for p in paths]}
def raw(o):return json.dumps(o,sort_keys=True,separators=(",",":")).encode()
plan=raw(wanted);pin=sha(plan)
def run(data):
    if data["approved"]!=wanted:raise ValueError("independent fixture roster changed")
    modes=["baseline","copy_absent","copy_empty","copy_older"]
    if [r["mode"] for r in data["rows"]]!=modes:raise ValueError("fixture roster changed")
    out=[]
    for r in data["rows"]:
        source=review(plan,raw(r["first"]["source"]),pin)
        store=review(plan,raw(r["first"]["settled_store"]),pin)
        receiver=review(plan,raw(r["second"]["receiver"]),pin)
        at_prompt=review(plan,raw(r["second"]["store_at_prompt"]),pin)
        if not source["matched"]:raise ValueError("source differs")
        row={"mode":r["mode"],"source":source["matched"],"store":store["matched"],"store_at_prompt":at_prompt["matched"],"receiver":receiver["matched"],"receiver_missing":len(receiver["missing_paths"]),"receiver_changed":len(receiver["changed_paths"]),"current_prompt":r["second"]["current_prompt"],"older_prompt":r["second"]["older_prompt"]}
        wanted_store=r["mode"]!="baseline";wanted_receiver=r["mode"]=="copy_absent"
        if row["store"]!=wanted_store or row["store_at_prompt"]!=wanted_store or row["receiver"]!=wanted_receiver or row["current_prompt"]!=wanted_receiver or row["older_prompt"]!=(r["mode"]=="copy_older"):raise ValueError("observed runtime boundary changed")
        out.append(row)
    return {"approved_sha256":pin,"rows":out}
if __name__=="__main__":print(json.dumps(run(json.load(open(sys.argv[1],encoding="utf-8"))),sort_keys=True,indent=2))
