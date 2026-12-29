import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing

from git_patch_receipt import sha
from seal_git_delivery import seal_captured
from sealed_task_delivery import capture, init, inspect, snapshot
from task_graph_store import token

ROOT = Path(__file__).resolve().parent


def encode(data):
    return json.dumps(data, sort_keys=True).encode()


class GitDeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="git delivery ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.repo)
        git("init", "-q", "--object-format=sha1")
        git("config", "user.email", "fictional@example.invalid")
        git("config", "user.name", "Fictional reviewer")
        (self.repo / "answer.txt").write_bytes(b"7\n")
        git("add", ".")
        git("commit", "-qm", "base")
        self.base = git("rev-parse", "HEAD").decode().strip()
        self.old_tree = git("write-tree").decode().strip()
        (self.repo / "answer.txt").write_bytes(b"42\n")
        git("add", ".")
        self.tree = git("write-tree").decode().strip()
        self.patch = git("diff", "--cached", "--binary", "HEAD")
        # Actual fictional tests run before the report is constructed.
        cmd = [sys.executable,"-c","from pathlib import Path; assert Path('answer.txt').read_text().strip()=='42'"]
        outcome = subprocess.run(cmd, cwd=self.repo, check=False)
        self.report = {"candidate_tree":self.tree,"exit_code":outcome.returncode,"command":["fictional check"]}
        self.db = self.root / "delivery.sqlite"
        self.initial = init(self.db, [{"id":"github-review","status":"open","dependencies":[]}])
        self.stage = self.root / "received"
        self.stage.mkdir()

    def make_artifacts(self, report=None):
        raw_report = encode(self.report if report is None else report)
        contract = encode({"base_commit":self.base,"result_tree":self.tree,
                           "patch_sha256":sha(self.patch),"test_report_sha256":sha(raw_report)})
        artifacts = {"contract.json":contract,"change.patch":self.patch,"report.json":raw_report}
        for name, payload in artifacts.items():
            (self.stage / name).write_bytes(payload)
        manifest = encode({"expected":token(self.initial),"task_id":"github-review","artifacts":[
            {"name":name,"size":len(raw),"sha256":sha(raw)} for name, raw in artifacts.items()]})
        return manifest, sha(manifest), sha(contract), artifacts

    def test_verified_capture_seals_original_bytes_after_stage_changed(self):
        manifest, pin, contract_pin, original = self.make_artifacts()
        captured = capture(self.stage, manifest, pin)
        (self.stage / "change.patch").write_bytes(b"later overwritten")
        result = seal_captured(self.repo, self.db, manifest, pin, captured, contract_pin)
        self.assertEqual(result["status"], "sealed")
        self.assertEqual(result["candidate_tree"], self.tree)
        self.assertEqual(result["upstream_submission"], "not_performed")
        self.assertEqual(snapshot(self.db)["graph"][0]["status"], "closed")
        with closing(sqlite3.connect(self.db)) as connection:
            stored = dict(connection.execute("SELECT name,payload FROM artifacts"))
        self.assertEqual(stored, original)
        observed = subprocess.check_output([sys.executable,"-S","-B",str(ROOT/"sealed_task_delivery.py"),
            "inspect",str(self.db),"github-review","--require-manifest-sha256",pin])
        self.assertEqual(json.loads(observed)["status"], "verified")
        self.assertEqual(seal_captured(self.repo,self.db,manifest,pin,captured,contract_pin)["status"],"stale")

    def test_independently_hashed_stale_report_blocks_close(self):
        data = dict(self.report, candidate_tree=self.old_tree)
        manifest, pin, contract_pin, _ = self.make_artifacts(data)
        with self.assertRaisesRegex(ValueError,"another tree"):
            seal_captured(self.repo,self.db,manifest,pin,capture(self.stage,manifest,pin),contract_pin)
        self.assertEqual(snapshot(self.db), self.initial)
        with closing(sqlite3.connect(self.db)) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM artifacts").fetchone()[0],0)

    def test_cli_blocks_wrong_contract_pin_then_accepts_exact_inputs(self):
        manifest, pin, contract_pin, _ = self.make_artifacts()
        path = self.root / "manifest.json"
        path.write_bytes(manifest)
        command = [sys.executable,"-O","-S","-B",str(ROOT/"seal_git_delivery.py"),str(self.repo),str(self.db),
                   str(path),str(self.stage),"--require-manifest-sha256",pin,"--require-contract-sha256"]
        first = subprocess.run(command+["0"*64],capture_output=True)
        self.assertEqual(first.returncode,2)
        self.assertEqual(snapshot(self.db),self.initial)
        result = subprocess.run(command+[contract_pin],capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"],"sealed")
        self.assertEqual(inspect(self.db,"github-review",pin)["artifact_count"],3)


if __name__ == "__main__":
    unittest.main()
