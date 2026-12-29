import hashlib,json,unittest
from poll_deadline_receipt import review_wire_admission
def raw(x):return json.dumps(x,sort_keys=True).encode()
def check(p,t):
    b=raw(p);return review_wire_admission(b,raw(t),hashlib.sha256(b).hexdigest())
class WireAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.p={"operation_id":"fixture","timeout_ns":100,"max_fetches":2,"max_wire_attempts":2,"require_remaining_budget":True}
        self.t={"operation_id":"fixture","complete":True,
            "fetches":[{"start_ns":0,"end_ns":20,"remaining_ns":100},{"start_ns":30,"end_ns":50,"remaining_ns":70}],
            "wire_attempts":[{"fetch_index":0,"start_ns":0,"read_timeout_ns":100},{"fetch_index":1,"start_ns":30,"read_timeout_ns":70}]}
    def test_independent_count_and_budget(self):
        self.assertTrue(check(self.p,self.t)["matched"])
        self.assertFalse(check(dict(self.p,max_wire_attempts=1),self.t)["matched"])
        self.assertFalse(check(dict(self.p,max_fetches=1),self.t)["matched"])
        self.assertFalse(check(self.p,dict(self.t,complete=False))["matched"])
        ws=[self.t["wire_attempts"][0],dict(self.t["wire_attempts"][1],read_timeout_ns=100)]
        self.assertEqual(check(self.p,dict(self.t,wire_attempts=ws))["unqualified_wire_budget_indexes"],[1])
    def test_temporal_ownership_and_late_wire(self):
        for ws in ([dict(self.t["wire_attempts"][0],fetch_index=1)],
                   [dict(self.t["wire_attempts"][0],start_ns=25)],
                   [self.t["wire_attempts"][1],self.t["wire_attempts"][0]]):
            with self.assertRaises(ValueError):check(self.p,dict(self.t,wire_attempts=ws))
        t={"operation_id":"fixture","complete":True,
           "fetches":[{"start_ns":0,"end_ns":101,"remaining_ns":100}],
           "wire_attempts":[{"fetch_index":0,"start_ns":0,"read_timeout_ns":100},{"fetch_index":0,"start_ns":100,"read_timeout_ns":100}]}
        r=check(self.p,t)
        self.assertEqual(r["logical_fetches"],1)
        self.assertEqual(r["wire_attempts"],2)
        self.assertEqual(r["late_wire_indexes"],[1])
        self.assertEqual(r["unqualified_wire_budget_indexes"],[1])
        self.assertFalse(r["matched"])
        with self.assertRaises(ValueError):review_wire_admission(raw(self.p),raw(t),"wrong")
