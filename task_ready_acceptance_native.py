"""Read actual producer's JSON plans, mutate copies, verify independently offline."""
import copy,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from task_graph_store import create,snapshot,token,compare_and_commit
from task_ready_acceptance import review

ROOT=Path(__file__).parent
ROWS=[{"id":k,"status":s,"dependencies":d} for k,s,d in [
("collect","open",[]),("review-a","open",["collect"]),("review-b","open",["collect"]),
("deliver","open",["review-a","review-b"]),("independent","open",[]),
("waiting-external","blocked",[]),("already-running","in_progress",[])]]
COSTS={"collect":3,"review-a":5,"review-b":4,"deliver":8,"independent":9,"waiting-external":100,"already-running":200}

def native():
    records=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);db=root/"graph.sqlite";req=root/"request.json";ap=root/"approved.json";dp=root/"delivered.json"
        rows=copy.deepcopy(ROWS);state=create(db,rows)
        prior=None
        for close in [None,"collect","review-a","review-b","deliver"]:
            if close:
                rows=[{**r,"status":"closed"} if r["id"]==close else r for r in rows]
                assert compare_and_commit(db,token(state),rows)["status"]=="applied"
                state=snapshot(db)
            before=hashlib.sha256(db.read_bytes()).digest()
            req.write_text(json.dumps({"expected":token(state),"costs":COSTS}))
            p=subprocess.run([sys.executable,"-S","-B",str(ROOT/"task_ready_plan.py"),str(db),str(req)],capture_output=True,text=True)
            assert p.returncode==0
            observed=json.loads(p.stdout);approved={"snapshot":state,"costs":COSTS}
            raw=json.dumps(approved,sort_keys=True).encode();ap.write_bytes(raw)
            pin=hashlib.sha256(raw).hexdigest()
            variants={"native":observed}
            if prior is not None:variants["previous_revision"]=prior
            wrong=copy.deepcopy(observed)
            wrong["ready"][0]["priority"]+=1;variants["wrong_priority"]=wrong
            wrong=copy.deepcopy(observed);wrong["ready"][0]["unfinished_impact_count"]+=1;variants["wrong_impact"]=wrong
            wrong=copy.deepcopy(observed);wrong["held"].pop();wrong["held_count"]-=1;variants["omitted_held"]=wrong
            wrong=copy.deepcopy(observed);wrong["ready"].append({"id":"waiting-external","priority":100,"unfinished_impact_count":1});wrong["ready_count"]+=1;variants["blocked_promoted"]=wrong
            if len(observed["ready"])>1:
                wrong=copy.deepcopy(observed);wrong["ready"].reverse();variants["wrong_order"]=wrong
            for name,result in variants.items():
                dp.write_text(json.dumps(result));saved=(ap.read_bytes(),dp.read_bytes())
                check=subprocess.run([sys.executable,"-S","-B",str(ROOT/"task_ready_acceptance.py"),str(ap),str(dp),"--require-approved-sha256",pin],capture_output=True,text=True)
                expected=review(approved,result)
                assert check.returncode==(0 if name=="native" else 1) and json.loads(check.stdout)==expected
                assert saved==(ap.read_bytes(),dp.read_bytes()) and hashlib.sha256(db.read_bytes()).digest()==before
                records.append({"revision":state["revision"],"variant":name,"accepted":expected["accepted"],"differences":expected["differences"]})
            prior=observed
    return {"records":records,"source_unchanged":True,"dispatch":False}

if __name__=="__main__":print(json.dumps(native(),indent=2,sort_keys=True))
