import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from task_graph_store import create, snapshot, token, compare_and_commit, canonical

ROOT=Path(__file__).resolve().parent
def row(id,status="open",deps=()):
    return {"id":id,"status":status,"dependencies":list(deps)}


class TaskGraphStoreTests(unittest.TestCase):
    def test_cross_process_stale_writers_never_overwrite(self):
        # Each pair independently commits one full proposal from the same
        # captured revision. The two real OS processes race for the DB lock.
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            cases=[
                ([row("A","in_progress"),row("B")],[row("A",deps=["B"]),row("B")]),
                ([row("A",deps=["B"]),row("B")],[row("A"),row("B",deps=["A"])]),
                ([row("A",deps=["B"]),row("B")],[row("A","closed"),row("B")]),
            ]
            for case,(left,right) in enumerate(cases):
                for trial in range(8):
                    db=root/f"{case}-{trial}.sqlite"
                    initial=create(db,[row("A"),row("B")])
                    paths=[]
                    for i,proposed in enumerate((left,right)):
                        request=root/f"{case}-{trial}-{i}.json"
                        request.write_text(json.dumps({"expected":token(initial),"proposed":proposed}))
                        paths.append(request)
                    procs=[subprocess.Popen([sys.executable,"-S","-O",str(ROOT/"task_graph_store.py"),"commit",str(db),str(p)],
                                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for p in paths]
                    actual=[]
                    try:
                        for proc in procs:
                            out,err=proc.communicate(timeout=15)
                            self.assertIn(proc.returncode,(0,1),err)
                            actual.append((proc.returncode,json.loads(out)))
                    finally:
                        for proc in procs:
                            if proc.poll() is None:
                                proc.kill()
                                proc.communicate()
                    self.assertEqual(sorted(x[0] for x in actual),[0,1])
                    winner=next(i for i,x in enumerate(actual) if x[0]==0)
                    current=snapshot(db)
                    self.assertEqual(current["graph"],canonical((left,right)[winner]))
                    self.assertEqual(current["revision"],1)
                    self.assertEqual(actual[winner][1],{"status":"applied","current":token(current)})
                    self.assertEqual(actual[1-winner][1],{"status":"stale","current":token(current)})

    def test_invalid_proposals_preserve_current_and_store_binding(self):
        with TemporaryDirectory() as tmp:
            a,b=Path(tmp)/"a.sqlite",Path(tmp)/"b.sqlite"
            base=[row("A"),row("B")]
            initial=create(a,base)
            other=create(b,base)
            with self.assertRaises(FileExistsError):
                create(a,base)
            self.assertEqual(compare_and_commit(a,token(other),base)["status"],"stale")
            bad=([row("A",deps=["B"]),row("B",deps=["A"])],
                 [row("A","closed",["B"]),row("B")],
                 [row("A",deps=["X"]),row("B")],
                 [row("A")])
            for proposed in bad:
                with self.assertRaises(ValueError):
                    compare_and_commit(a,token(initial),proposed)
                self.assertEqual(snapshot(a),initial)
            self.assertEqual(compare_and_commit(a,token(initial),base)["status"],"applied")
            self.assertEqual(compare_and_commit(a,token(initial),base)["status"],"stale")
            self.assertEqual(snapshot(a)["revision"],1)

    def test_fresh_explicit_proposal_uses_current_state_not_auto_retry(self):
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/"graph.sqlite"
            initial=create(db,[row("A"),row("B")])
            first=[row("A","in_progress"),row("B")]
            self.assertEqual(compare_and_commit(db,token(initial),first)["status"],"applied")
            self.assertEqual(compare_and_commit(db,token(initial),[row("A",deps=["B"]),row("B")])["status"],"stale")
            current=snapshot(db)
            combined=[row("A","in_progress",["B"]),row("B")]
            self.assertEqual(compare_and_commit(db,token(current),combined)["status"],"applied")
            self.assertEqual(snapshot(db)["graph"],combined)


    def test_killed_writer_rolls_back_uncommitted_graph(self):
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/"graph.sqlite"
            initial=create(db,[row("A"),row("B")])
            # Native SQLite control: a separate process has written inside
            # BEGIN IMMEDIATE but has not committed; process death must not
            # expose its revision/body as a settled state.
            code = """import sqlite3,sys,time
db=sqlite3.connect(sys.argv[1],isolation_level=None)
db.execute('BEGIN IMMEDIATE')
db.execute('UPDATE graph SET revision=revision+1,body=? WHERE singleton=1',(sys.argv[2],))
print('uncommitted',flush=True)
time.sleep(30)
"""
            from task_graph_store import encode
            proc=subprocess.Popen([sys.executable,"-S","-c",code,str(db),encode([row("A","closed"),row("B")])],
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                self.assertEqual(proc.stdout.readline().strip(),"uncommitted")
                # Reader while writer is still uncommitted sees the old graph.
                self.assertEqual(snapshot(db),initial)
            finally:
                proc.kill()
                proc.communicate(timeout=10)
            self.assertEqual(snapshot(db),initial)
            self.assertEqual(compare_and_commit(db,token(initial),[row("A","in_progress"),row("B")])["status"],"applied")
