import unittest
from fractions import Fraction
from local_cpu_budget import parse_cpu_max,assess
class BudgetTests(unittest.TestCase):
    def test_fractional_quotas_and_nested_limits(self):
        self.assertEqual(parse_cpu_max("150000 100000\n"),Fraction(3,2))
        r=assess(192,list(range(8)),["max 100000","400000 100000","150000 100000"])
        self.assertEqual(r["visible_nominal_cpu_equivalent_cap"],"3/2")
        self.assertEqual(r["cpu_bound_worker_starting_hint"],2)
    def test_unknown_and_unlimited_distinction(self):
        a=assess(192,[1,5,8]);b=assess(192,[1,5,8],["max 100000"])
        self.assertFalse(a["quota_entries_supplied"]);self.assertTrue(b["quota_entries_supplied"])
        self.assertEqual(a["visible_nominal_cpu_equivalent_cap"],b["visible_nominal_cpu_equivalent_cap"])
    def test_half_cpu(self):
        r=assess(8,[0,1],["50000 100000"])
        self.assertEqual(r["visible_nominal_cpu_equivalent_cap"],"1/2")
        self.assertEqual(r["cpu_bound_worker_starting_hint"],1)
    def test_invalid_evidence(self):
        for q in ["0 100000","max 0","-1 100000","1 x","max","2 3 4"]:
            with self.subTest(q=q),self.assertRaises(ValueError):parse_cpu_max(q)
        for a in [[],[0,0],[-1],[True],[[0]]]:
            with self.subTest(affinity=a),self.assertRaises(ValueError):assess(8,a)
    def test_evidence_not_assumed_complete(self):
        v=assess(192,[2,4],["max 100000"])
        self.assertEqual(v["quota_entries"],["max 100000"])
        self.assertIn("completeness unverified",v["scope"])
        self.assertEqual(v["visible_nominal_cpu_equivalent_cap"],"2")
        v=assess(192,[2,4],["1000000 100000"])
        self.assertEqual(v["visible_nominal_cpu_equivalent_cap"],"2")
    def test_non_ascii_and_oversized(self):
        for q in ["１２ １０","1 "+"9"*129,None,"² 10"]:
            with self.subTest(q=q),self.assertRaises(ValueError):parse_cpu_max(q)
    def test_actual_child_affinity(self):
        import os, subprocess, sys, json
        if not hasattr(os,"sched_getaffinity"):
            self.skipTest("Linux affinity API required")
        ids=sorted(os.sched_getaffinity(0))
        for n in sorted(set([1,min(2,len(ids))])):
            code=("import os,json;from local_cpu_budget import assess;"
                  f"os.sched_setaffinity(0,{set(ids[:n])!r});"
                  "print(json.dumps(assess(os.cpu_count(),sorted(os.sched_getaffinity(0)))))")
            v=json.loads(subprocess.check_output([sys.executable,"-B","-c",code],text=True))
            self.assertEqual(v["affinity_ids"],ids[:n])
            self.assertEqual(v["visible_nominal_cpu_equivalent_cap"],str(n))
            self.assertFalse(v["quota_entries_supplied"])
        self.assertEqual(sorted(os.sched_getaffinity(0)),ids)
    def test_quota_file_bounds(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from local_cpu_budget import read_quota
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/"cpu.max"
            f.write_bytes(b"150000 100000\n")
            self.assertEqual(read_quota(f),"150000 100000\n")
            f.write_bytes(b"9"*129)
            with self.assertRaises(ValueError):read_quota(f)
            f.write_bytes(b"\xff")
            with self.assertRaises(UnicodeError):read_quota(f)
