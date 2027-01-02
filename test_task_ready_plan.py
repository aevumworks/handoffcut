import hashlib,json,random,subprocess,sys,tempfile,unittest
from pathlib import Path
from task_ready_plan import plan,from_store
from task_graph_store import create,compare_and_commit,snapshot,token

def row(k,status="open",deps=()):
    return {"id":k,"status":status,"dependencies":list(deps)}

def independent(rows,costs):
    tasks={r["id"]:r for r in rows};ready=[]
    for k,r in tasks.items():
        if r["status"]!="open" or any(tasks[d]["status"]!="closed" for d in r["dependencies"]):continue
        found={k};todo=[k]
        while todo:
            current=todo.pop()
            for j,v in tasks.items():
                if current in v["dependencies"] and j not in found:found.add(j);todo.append(j)
        remains=[i for i in found if tasks[i]["status"]!="closed"]
        ready.append({"id":k,"priority":sum(costs[i] for i in remains),"unfinished_impact_count":len(remains)})
    return sorted(ready,key=lambda r:(-r["priority"],r["id"]))

class Ready(unittest.TestCase):
    def test_ready(self):
        rows=[row("A","closed"),row("B",deps=["A"]),row("C",deps=["B"]),row("D","blocked",["A"]),row("E"),row("F","in_progress")]
        costs={"A":100,"B":2,"C":10,"D":99,"E":4,"F":1000}
        r=plan(rows,costs);self.assertEqual([x["id"] for x in r["ready"]],["B","E"]);self.assertEqual(r["ready"][0]["priority"],12)
    def test_independent(self):
        for seed in range(128):
            rng=random.Random(seed);rows=[];costs={}
            for i in range(24):
                k=f"T{i:02}";deps=sorted({rng.choice(rows)["id"] for _ in range(rng.randrange(4))}) if rows else []
                closed=all(next(r for r in rows if r["id"]==d)["status"]=="closed" for d in deps)
                status=rng.choice(["open","blocked","in_progress","closed"] if closed else ["open","blocked","in_progress"])
                rows.append(row(k,status,deps));costs[k]=rng.randrange(30)
            rng.shuffle(rows);self.assertEqual(plan(rows,costs)["ready"],independent(rows,costs))
    def test_stale_real_sqlite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"graph.sqlite";other=Path(d)/"other.sqlite";req=Path(d)/"request.json"
            rows=[row("A"),row("B",deps=["A"])];costs={"A":2,"B":5}
            s=create(p,rows);old=token(s);create(other,rows)
            h=lambda:hashlib.sha256(p.read_bytes()).hexdigest()
            b=h();request={"expected":old,"costs":costs}
            result=from_store(p,request);self.assertEqual(result["ready"][0]["id"],"A");self.assertEqual(h(),b)
            self.assertEqual(from_store(other,request)["status"],"stale")
            req.write_text(json.dumps(request));cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("task_ready_plan.py")),str(p),str(req)]
            a=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(a.returncode,0);self.assertEqual(json.loads(a.stdout),result);self.assertEqual(h(),b)
            self.assertEqual(compare_and_commit(p,old,[row("A","closed"),row("B",deps=["A"])])["status"],"applied");b=h()
            stale=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(stale.returncode,1);self.assertNotIn("ready",json.loads(stale.stdout));self.assertEqual(h(),b)
            fresh={"expected":token(snapshot(p)),"costs":costs};self.assertEqual(from_store(p,fresh)["ready"],[{"id":"B","priority":5,"unfinished_impact_count":1}])
            self.assertEqual(h(),b)
    def test_invalid(self):
        with self.assertRaises(ValueError):plan([row("A")],{"B":3})
        with self.assertRaises(ValueError):plan([row("A")],{"A":True})
if __name__=="__main__":unittest.main()
