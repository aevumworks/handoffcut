import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from git_patch_receipt import replay_tree, verify, sha


def encode(x):
    return json.dumps(x, sort_keys=True).encode()


class GitPatchReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="handoff fixture ")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.git("init", "-q", "--object-format=sha1")
        self.git("config", "user.email", "fictional@example.invalid")
        self.git("config", "user.name", "Fictional reviewer")
        (self.repo / "answer.txt").write_bytes(b"before\n")
        (self.repo / "blob.bin").write_bytes(b"\0before\xff")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD").decode().strip()
        (self.repo / "answer.txt").write_bytes(b"after\n")
        (self.repo / "blob.bin").write_bytes(b"\0after\xff")
        self.git("add", ".")
        self.patch = self.git("diff", "--cached", "--binary", "HEAD")
        self.tree = self.git("write-tree").decode().strip()
        # Actual test fixture runs against the candidate, reports its tree.
        result = subprocess.run([sys.executable, "-c", "from pathlib import Path; assert Path('answer.txt').read_bytes()==b'after\\n'"], cwd=self.repo)
        self.report = encode({"candidate_tree": self.tree, "exit_code": result.returncode, "command": ["fixture-check"]})
        self.contract = {"base_commit": self.base, "result_tree": self.tree,
                         "patch_sha256": sha(self.patch), "test_report_sha256": sha(self.report)}
        (self.repo / "answer.txt").write_bytes(b"dirty worktree\n")
        (self.repo / "untracked.txt").write_bytes(b"keep\n")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo)

    def verify(self, contract=None, patch=None, report=None):
        raw = encode(self.contract if contract is None else contract)
        return verify(self.repo, raw, sha(raw), self.patch if patch is None else patch,
                      self.report if report is None else report)

    def snapshot(self):
        objects = sorted((str(p.relative_to(self.repo)), hashlib.sha256(p.read_bytes()).hexdigest())
                         for p in (self.repo / ".git" / "objects").rglob("*") if p.is_file())
        return (self.git("status", "--porcelain=v1"), self.git("rev-parse", "HEAD"),
                (self.repo / ".git" / "index").read_bytes(), objects,
                (self.repo / "answer.txt").read_bytes(), (self.repo / "untracked.txt").read_bytes())

    def test_native_text_and_binary_replay_does_not_mutate_source(self):
        before = self.snapshot()
        result = self.verify()
        self.assertEqual(result["candidate_tree"], self.tree)
        self.assertEqual(result["test_execution"], "not_performed")
        self.assertEqual(before, self.snapshot())

    def test_stale_successful_report_with_valid_hash_is_rejected(self):
        prior = self.git("rev-parse", "HEAD^{tree}").decode().strip()
        report = encode({"candidate_tree": prior, "exit_code": 0, "command": ["fixture-check"]})
        contract = dict(self.contract, test_report_sha256=sha(report))
        with self.assertRaisesRegex(ValueError, "another tree"):
            self.verify(contract, report=report)

    def test_correct_patch_with_wrong_approved_tree_is_rejected(self):
        prior = self.git("rev-parse", "HEAD^{tree}").decode().strip()
        with self.assertRaisesRegex(ValueError, "result tree mismatch"):
            self.verify(dict(self.contract, result_tree=prior))

    def test_wrong_bytes_or_nonzero_report_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "artifact identity"):
            self.verify(patch=self.patch+b"\n")
        report = encode({"candidate_tree": self.tree, "exit_code": 1, "command": ["fixture-check"]})
        with self.assertRaisesRegex(ValueError, "unsuccessful"):
            self.verify(dict(self.contract, test_report_sha256=sha(report)), report=report)

    def test_ref_or_tree_cannot_replace_exact_commit(self):
        for base in ("HEAD", self.tree):
            with self.subTest(base=base), self.assertRaises(ValueError):
                replay_tree(self.repo, base, self.patch)

    def test_cli_does_not_execute_reported_command(self):
        sentinel = self.repo / "never-run.txt"
        report = encode({"candidate_tree": self.tree, "exit_code": 0, "command": [
            sys.executable, "-c", "from pathlib import Path; Path('never-run.txt').touch()"]})
        contract = encode(dict(self.contract, test_report_sha256=sha(report)))
        paths = [self.repo / name for name in ("contract.json", "change.patch", "report.json")]
        for path, raw in zip(paths, (contract, self.patch, report)):
            path.write_bytes(raw)
        output = subprocess.run([sys.executable, "-S", "-B", str(Path(__file__).with_name("git_patch_receipt.py")),
                                 str(self.repo), *map(str, paths), "--require-contract-sha256", sha(contract)],
                                cwd=self.repo, capture_output=True, check=True)
        self.assertEqual(json.loads(output.stdout)["status"], "identities_match")
        self.assertFalse(sentinel.exists())

    def test_sha256_git_repository(self):
        with tempfile.TemporaryDirectory(prefix="handoff sha256 ") as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root)
            git("init", "-q", "--object-format=sha256")
            git("config", "user.email", "fixture@example.invalid")
            git("config", "user.name", "Fixture")
            (root / "mode.txt").write_bytes(b"same bytes\n")
            git("add", ".")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD").decode().strip()
            git("update-index", "--chmod=+x", "mode.txt")
            tree = git("write-tree").decode().strip()
            patch = git("diff", "--cached", "--binary", "HEAD")
            self.assertEqual(len(base), 64)
            self.assertEqual(len(tree), 64)
            self.assertEqual(replay_tree(root, base, patch), tree)

    def test_wrong_pin_rejected(self):
        with self.assertRaisesRegex(ValueError,"approval"):
            verify(self.repo, encode(self.contract), "0"*64, self.patch, self.report)


if __name__ == "__main__":
    unittest.main()
