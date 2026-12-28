from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from sealed_task_delivery import init,snapshot,capture,commit_capture,inspect,sha
from task_graph_store import token

ROOT=Path(__file__).resolve().parent
BASE=[{"id":"A","status":"open","dependencies":[]},{"id":"B","status":"open","dependencies":[]}]
DATA={"report.json":b'{"id":"A","total":17}'}

def contract(s,task,payloads):
    raw=json.dumps({"expected":token(s),"task_id":task,"artifacts":[
        {"name":n,"size":len(b),"sha256":sha(b)} for n,b in payloads.items()]}).encode()
    return raw,sha(raw)


class SealedTaskDeliveryTests(unittest.TestCase):
    def test_stored_bytes_survive_stage_change_and_wrong_pin_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);db=root/"store.sqlite";stage=root/"stage";stage.mkdir()
            s=init(db,BASE);raw,pin=contract(s,"A",DATA)
            file=stage/"report.json";file.write_bytes(DATA["report.json"])
            captured=capture(stage,raw,pin)
            # Capture exact approved bytes, then mutate the external path.
            file.write_bytes(b"replaced")
            self.assertEqual(commit_capture(db,raw,pin,captured)["status"],"sealed")
            self.assertEqual(inspect(db,"A",pin)["artifact_bytes"],len(DATA["report.json"]))
            with closing(sqlite3.connect(db)) as c:
                self.assertEqual(c.execute("SELECT payload FROM artifacts").fetchone()[0],DATA["report.json"])
            self.assertEqual(snapshot(db)["graph"][0]["status"],"closed")
            self.assertEqual(commit_capture(db,raw,pin,captured)["status"],"stale")
            with self.assertRaises(ValueError):inspect(db,"A","0"*64)
            with self.assertRaises(ValueError):capture(stage,raw,pin)
            # Native optimized CLI independently checks stored content, not stage.
            check=subprocess.run([sys.executable,"-S","-O",str(ROOT/"sealed_task_delivery.py"),
                "inspect",str(db),"A","--require-manifest-sha256",pin],capture_output=True,text=True)
            self.assertEqual(check.returncode,0,check.stderr)
            self.assertEqual(json.loads(check.stdout)["status"],"verified")
            with closing(sqlite3.connect(db)) as c:
                c.execute("UPDATE artifacts SET payload=?",(b"tampered",));c.commit()
            with self.assertRaises(ValueError):inspect(db,"A",pin)

    def test_reject_missing_extra_changed_and_unapproved_graph(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);db=root/"store.sqlite";stage=root/"stage";stage.mkdir()
            graph=[{**BASE[0],"dependencies":["B"]},BASE[1]]
            s=init(db,graph);raw,pin=contract(s,"A",DATA)
            with self.assertRaises(ValueError):capture(stage,raw,pin)
            (stage/"report.json").write_bytes(DATA["report.json"])
            extra=stage/"extra";extra.write_bytes(b"x")
            with self.assertRaises(ValueError):capture(stage,raw,pin)
            extra.unlink()
            with self.assertRaises(ValueError):commit_capture(db,raw,pin,{"report.json":b"bad"})
            with self.assertRaises(ValueError):commit_capture(db,raw,pin,DATA)
            self.assertEqual(snapshot(db),s)

    def test_sqlite_rollback_does_not_leave_orphan_seal_or_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"store.sqlite";s=init(db,BASE);raw,pin=contract(s,"A",DATA)
            with closing(sqlite3.connect(db)) as c:
                c.execute("CREATE TRIGGER reject_update BEFORE UPDATE ON delivery_state BEGIN SELECT RAISE(ABORT,'fixture failure'); END")
                c.commit()
            with self.assertRaises(sqlite3.Error):commit_capture(db,raw,pin,DATA)
            self.assertEqual(snapshot(db),s)
            with closing(sqlite3.connect(db)) as c:
                self.assertEqual(c.execute("SELECT count(*) FROM artifacts").fetchone()[0],0)
                self.assertEqual(c.execute("SELECT count(*) FROM seals").fetchone()[0],0)

    def test_competing_cli_writers_one_seal_and_one_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for n in range(6):
                db=root/f"store{n}.sqlite";s=init(db,BASE)
                processes=[];pins=[]
                for task in ("A","B"):
                    stage=root/f"stage{n}{task}";stage.mkdir()
                    (stage/"report.json").write_bytes(DATA["report.json"])
                    raw,pin=contract(s,task,DATA);pins.append(pin)
                    f=root/f"manifest{n}{task}.json";f.write_bytes(raw)
                    processes.append(subprocess.Popen([sys.executable,"-S","-O",str(ROOT/"sealed_task_delivery.py"),
                        "seal",str(db),str(f),str(stage),"--require-manifest-sha256",pin],
                        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True))
                results=[]
                try:
                    for p in processes:
                        out,err=p.communicate(timeout=15)
                        self.assertIn(p.returncode,(0,1),err)
                        results.append((p.returncode,json.loads(out)))
                finally:
                    for p in processes:
                        if p.poll() is None:p.kill();p.communicate()
                self.assertEqual(sorted(r[0] for r in results),[0,1])
                winner=next(i for i,r in enumerate(results) if r[0]==0)
                state=snapshot(db)
                self.assertEqual(state["revision"],1)
                self.assertEqual(len(state["seals"]),1)
                self.assertEqual(state["graph"][winner]["status"],"closed")
                self.assertEqual(state["graph"][1-winner]["status"],"open")
                self.assertEqual(inspect(db,("A","B")[winner],pins[winner])["status"],"verified")
                with closing(sqlite3.connect(db)) as c:
                    self.assertEqual(c.execute("SELECT count(*) FROM artifacts").fetchone()[0],1)
