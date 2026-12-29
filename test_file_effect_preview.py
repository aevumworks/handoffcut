import hashlib
import json
import unittest
from file_effect_preview import verify


class EffectPreviewTests(unittest.TestCase):
    def check(self, approved, planned, preview, count):
        raw=json.dumps({"paths":approved}).encode()
        return verify(raw, hashlib.sha256(raw).hexdigest(),
                      {"plan_paths":planned,"preview_paths":preview,"preview_count":count})

    def test_repeat_path_is_one_effect_but_same_basename_different_paths_are_two(self):
        paths=["client/index.ts","server/index.ts"]
        self.assertEqual(self.check(paths,paths*3,paths,2)["status"],"identities_match")
        r=self.check(paths,paths*3,["index.ts"],1)
        self.assertEqual(r["reasons"],["preview_roster_mismatch","preview_count_mismatch"])

    def test_same_count_wrong_roster(self):
        p=["a/index.ts","b/index.ts"]
        r=self.check(p,p,["a/index.ts","c/index.ts"],2)
        self.assertEqual(r["reasons"],["preview_roster_mismatch"])
        r=self.check(p,["a/index.ts","c/index.ts"],["a/index.ts","c/index.ts"],2)
        self.assertEqual(r["reasons"],["planned_roster_mismatch"])

    def test_duplicate_preview_and_wrong_pin(self):
        self.assertIn("duplicate_preview_identity",self.check(["a"],["a"],["a","a"],1)["reasons"])
        with self.assertRaisesRegex(ValueError,"approval"):
            verify(b'{"paths":["a"]}',"0"*64,{})

    def test_all_45_actual_fixture_shape_controls(self):
        accepted=0; wrong_counts=0
        for n in range(1,6):
            for names in range(1,4):
                for repeats in range(1,4):
                    paths=[f"dir{i}/item{i%names}.ts" for i in range(n)]
                    labels=sorted({p.split('/')[-1] for p in paths})
                    old=self.check(paths,paths*repeats,labels,len(labels))
                    self.assertEqual(old["status"],"rejected") # labels alone don't prove identity
                    wrong_counts+=len(labels)!=n
                    good=self.check(paths,paths*repeats,paths,n)
                    accepted+=good["status"]=="identities_match"
        self.assertEqual((accepted,wrong_counts),(45,27))


if __name__=="__main__":
    unittest.main()
