import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from sqlite_turn_snapshot_receipt import review,sha


class TurnSnapshotTests(unittest.TestCase):
    def test_native_wal_only_commits_and_copy_vs_backup(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);live=root/"live.sqlite"
            writer=sqlite3.connect(live)
            try:
                self.assertEqual(writer.execute("PRAGMA journal_mode=WAL").fetchone()[0],"wal")
                writer.execute("PRAGMA wal_autocheckpoint=0")
                writer.execute("CREATE TABLE turns(id INTEGER PRIMARY KEY,body TEXT NOT NULL)")
                writer.execute("INSERT INTO turns VALUES(1,'first')");writer.commit()
                writer.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                initial=live.read_bytes()
                writer.execute("INSERT INTO turns VALUES(2,'second')");writer.commit()
                self.assertEqual(live.read_bytes(),initial)
                self.assertEqual(writer.execute("SELECT id FROM turns ORDER BY id").fetchall(),[(1,),(2,)])
                copy=root/"copy.sqlite";shutil.copyfile(live,copy)
                full=root/"backup.sqlite"
                backup=sqlite3.connect(full)
                try:writer.backup(backup)
                finally:backup.close()
                plan=json.dumps([{"id":i,"body_sha256":sha(v.encode())} for i,v in [(1,"first"),(2,"second")]]).encode()
                pin=sha(plan)
                before={f:f.read_bytes() for f in (copy,full)}
                a,b=review(plan,pin,copy),review(plan,pin,full)
                self.assertTrue(a["quick_check_ok"] and b["quick_check_ok"])
                self.assertEqual(a["missing_ids"],[2]);self.assertFalse(a["matched"])
                self.assertTrue(b["matched"])
                with self.assertRaises(ValueError):review(plan,pin,live)
                f=root/"plan.json";f.write_bytes(plan)
                for path,code in ((copy,1),(full,0),(live,2)):
                    proc=subprocess.run([sys.executable,"-O","-S","-B",str(Path(__file__).with_name("sqlite_turn_snapshot_receipt.py")),
                                         str(f),str(path),"--require-plan-sha256",pin],capture_output=True,timeout=10)
                    self.assertEqual(proc.returncode,code,proc.stderr)
                self.assertEqual(before,{p:p.read_bytes() for p in before})
                self.assertEqual(live.read_bytes(),initial)
            finally:writer.close()

    def test_equal_count_changed_body_and_pin(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"snapshot.sqlite";c=sqlite3.connect(p)
            c.execute("CREATE TABLE turns(id INTEGER PRIMARY KEY,body TEXT NOT NULL)")
            c.execute("INSERT INTO turns VALUES(1,'different')");c.commit();c.close()
            plan=json.dumps([{"id":1,"body_sha256":sha(b"approved")}]).encode()
            pin=sha(plan);r=review(plan,pin,p)
            self.assertEqual(r["changed_ids"],[1]);self.assertFalse(r["matched"])
            with self.assertRaises(ValueError):review(plan,"0"*64,p)
