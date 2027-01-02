"""An invented native SQLite handoff, with explicit revisions and no dispatch."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from task_graph_store import create,snapshot,token,compare_and_commit
from task_ready_plan import from_store

def replay():
    rows=[{"id":k,"status":s,"dependencies":d} for k,s,d in [
      ("collect","open",[]),("review-a","open",["collect"]),("review-b","open",["collect"]),
      ("deliver","open",["review-a","review-b"]),("independent","open",[]),
      ("waiting-external","blocked",[]),("already-running","in_progress",[])]]
    costs={"collect":3,"review-a":5,"review-b":4,"deliver":8,"independent":9,"waiting-external":100,"already-running":200}
    records=[]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);db=root/"graph.sqlite";request=root/"request.json"
        state=create(db,rows)
        previous=None
        for stage,close in [("initial",None),("collected","collect"),("first-review","review-a"),("second-review","review-b"),("delivered","deliver")]:
            if close:
                previous=token(state)
                rows=[{**r,"status":"closed"} if r["id"]==close else r for r in rows]
                assert compare_and_commit(db,previous,rows)["status"]=="applied"
                state=snapshot(db)
            now=token(state);before=hashlib.sha256(db.read_bytes()).hexdigest()
            req={"expected":now,"costs":costs};request.write_text(json.dumps(req))
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("task_ready_plan.py")),str(db),str(request)]
            result=from_store(db,req);proc=subprocess.run(cmd,capture_output=True,text=True)
            assert proc.returncode==0 and json.loads(proc.stdout)==result
            stale_rejected=False
            if previous:
                request.write_text(json.dumps({"expected":previous,"costs":costs}))
                stale=subprocess.run(cmd,capture_output=True,text=True)
                assert stale.returncode==1 and "ready" not in json.loads(stale.stdout)
                stale_rejected=True
            assert hashlib.sha256(db.read_bytes()).hexdigest()==before
            records.append({"stage":stage,"revision":now["revision"],"ready":result["ready"],"held_count":result["held_count"],"stale_rejected":stale_rejected})
    return {"stages":records,"db_unchanged_during_read":True,"actual_dispatch":False}
if __name__=="__main__":print(json.dumps(replay(),indent=2))
