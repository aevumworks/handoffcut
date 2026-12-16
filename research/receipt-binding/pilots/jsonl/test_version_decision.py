import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from receiver import STATIONS, commit, create, export, seal
from version_decision import assess


class TestVersionDecision(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "physical"
        self.path = self.root.parent / "export.jsonl"
        create(self.root)

    def view(self, *rows, cutoff=30, scope=STATIONS, history="full", replay=False):
        for row in rows:
            commit(self.root, *row)
        seal(self.root, 31)
        export(self.root, self.path, cutoff, scope=scope, history=history, replay=replay)
        return assess(self.root, self.path, cutoff=cutoff, scope=scope, history=history, replay=replay)

    def test_correct_version_and_verified_replayed_record(self):
        x = self.view(("iris","first",23,"v2"), replay=True)
        self.assertEqual(x, dict(status="ok", exactly_once="yes", at_least_once="yes"))

    def test_distinct_same_version_effects(self):
        x = self.view(("iris","first",23,"v2"), ("iris","second",23,"v2"))
        self.assertEqual(x, dict(status="ok", exactly_once="no", at_least_once="yes"))

    def test_wrong_latest_cannot_refute_prior_correct_version(self):
        x = self.view(("iris","first",23,"v2"), ("iris","later",24,"v1"), history="latest-only")
        self.assertEqual(x, dict(status="ok", exactly_once="no", at_least_once="unknown"))

    def test_matching_version_in_other_authority_is_not_good(self):
        x = self.view(("ochre","first",23,"v2"))
        self.assertEqual(x, dict(status="ok", exactly_once="no", at_least_once="no"))

    def test_missing_version_identifies_uncertainty(self):
        x = self.view(("iris","legacy",23))
        self.assertEqual(x, dict(status="ok", exactly_once="unknown", at_least_once="unknown"))

    def test_relabeling_an_actual_effect_fails_qualification(self):
        self.view(("iris","old",23,"v1"))
        r = json.loads(self.path.read_text())
        r["records"][0]["version"] = "v2"
        self.path.write_text(json.dumps(r),encoding="utf-8")
        self.assertEqual(assess(self.root,self.path,cutoff=30),
                         {"status":"invalid_evidence"})

    def test_left_out_authority_is_not_full_coverage(self):
        x = self.view(("iris","night",23,"v2"), ("ochre","night",30,"v2"), scope=("iris",))
        self.assertEqual(x, dict(status="ok", exactly_once="unknown", at_least_once="yes"))

    def test_after_cut_version_does_not_change_census(self):
        x = self.view(("iris","first",30,"v2"), ("iris","later",31,"v1"))
        self.assertEqual(x, dict(status="ok", exactly_once="yes", at_least_once="yes"))

