from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from freeze_readiness import ROLES, REQUIRED, STRATA, check, no_duplicates


class TestReadiness(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = {"schema":1,"phase":"pre-freeze","collected":False,
                     "roles":{name:f"p{i}" for i,name in enumerate(ROLES)},
                     "strata":[dict(STRATA),dict(STRATA)],"artifacts":{}}
        for name in REQUIRED:
            contents = name.encode()
            (self.root / name).write_bytes(contents)
            self.plan["artifacts"][name] = {"path":name, "sha256":sha256(contents).hexdigest()}

    def run_check(self):
        return check(self.root,self.plan)

    def test_known_metadata_does_not_establish_independence_or_run_study(self):
        result = self.run_check()
        self.assertEqual(result["status"], "metadata_ready_for_independent_review")
        self.assertFalse(result["independence_verified"])
        self.assertFalse(result["this_tool_runs_holdout"])

    def test_block_incomplete_role_and_reused_roles(self):
        self.plan["roles"]["operator"] = None
        self.plan["roles"]["scorer"] = self.plan["roles"]["oracle"]
        self.assertIn("ROLE_MISSING:operator",self.run_check()["blockers"])
        self.assertIn("ROLES_NOT_SEPARATE",self.run_check()["blockers"])

    def test_changed_locked_file_blocks(self):
        (self.root / "scorer").write_bytes(b"new content")
        self.assertIn("ARTIFACT_CHANGED:scorer",self.run_check()["blockers"])

    def test_reused_adapter_cannot_qualify(self):
        self.plan["artifacts"]["adapter_2"] = self.plan["artifacts"]["adapter_1"]
        r = self.run_check()
        self.assertIn("ARTIFACT_PATH_REUSED:adapter_2",r["blockers"])
        self.assertIn("DUPLICATE_BYTES:adapter_1/adapter_2",r["blockers"])

    def test_path_escape_and_symbolic_link_are_rejected(self):
        (self.root/"link").symlink_to(self.root/"scorer")
        for path in ("../scorer","link","./scorer","/tmp/scorer"):
            with self.subTest(path=path):
                self.plan["artifacts"]["scorer"]["path"] = path
                self.assertIn("ARTIFACT_UNREADABLE:scorer",self.run_check()["blockers"])

    def test_reports_noninteger_allocation_and_wrong_phase(self):
        self.plan["strata"][1]["retry"] = 20.0
        self.plan["collected"] = True
        r = self.run_check()
        self.assertIn("UNEXPECTED_ALLOCATION",r["blockers"])
        self.assertIn("COLLECTION_NOT_AT_PRE_FREEZE",r["blockers"])

    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError,"duplicate JSON key"):
            json.loads('{"phase":"pre-freeze","phase":"collected"}',object_pairs_hook=no_duplicates)

