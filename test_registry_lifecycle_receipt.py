import hashlib,json,unittest
from copy import deepcopy
from registry_lifecycle_receipt import review,expected

def raw(obj):return json.dumps(obj,sort_keys=True).encode()
def pair():
    p={"schema":"registry-lifecycle-plan-v1","events":[
        {"op":"acquire","lease":"a","server":"s","owner":"same-owner"},
        {"op":"acquire","lease":"b","server":"s","owner":"same-owner"},
        {"op":"acquire","lease":"x","server":"t","owner":"same-owner"},
        {"op":"refresh","id":"r1","server":"s"},
        {"op":"release","lease":"a"},
        {"op":"refresh","id":"r2","server":"s"},
        {"op":"release","lease":"b"},
        {"op":"refresh","id":"r3","server":"s"},
        {"op":"refresh","id":"r4","server":"t"}]}
    b=raw(p);pin=hashlib.sha256(b).hexdigest()
    c={"schema":"registry-lifecycle-capture-v1","plan_sha256":pin,"refreshes":[
        {"id":"r1","server":"s","leases":["b","a"]},{"id":"r2","server":"s","leases":["b"]},
        {"id":"r3","server":"s","leases":[]},{"id":"r4","server":"t","leases":["x"]}]}
    return p,b,pin,c

class Test(unittest.TestCase):
    def test_match_unordered_but_unique(self):
        _,p,pin,c=pair();self.assertTrue(review(p,raw(c),pin)["matched"])
    def test_same_count_wrong_owner_lifetime(self):
        _,p,pin,c=pair();c["refreshes"][1]["leases"]=["a"];r=review(p,raw(c),pin)
        self.assertFalse(r["matched"]);self.assertEqual((r["missing_leases"],r["unexpected_lease_entries"]),(1,1))
    def test_duplicate_is_not_match(self):
        _,p,pin,c=pair();c["refreshes"][0]["leases"]=["a","a"];r=review(p,raw(c),pin)
        self.assertEqual((r["missing_leases"],r["duplicate_entries"]),(1,1));self.assertFalse(r["matched"])
    def test_explicit_empty_vs_unavailable(self):
        _,p,pin,c=pair();c["refreshes"][2]["leases"]=None;r=review(p,raw(c),pin);self.assertEqual(r["unavailable_refreshes"],1)
        c["refreshes"].pop(2);r=review(p,raw(c),pin);self.assertEqual(r["missing_refreshes"],1)
    def test_server_mismatch_and_extra(self):
        _,p,pin,c=pair();c["refreshes"][1]["server"]="t";c["refreshes"].append({"id":"unexpected","server":"s","leases":[]})
        r=review(p,raw(c),pin);self.assertEqual((r["wrong_server_refreshes"],r["unexpected_refreshes"]),(1,1));self.assertFalse(r["execution_authorized"])
    def test_bad_lifecycle_and_pin(self):
        obj,p,pin,c=pair()
        for event in ({"op":"acquire","lease":"a","owner":"old","server":"s"},{"op":"release","lease":"a"}):
            bad=deepcopy(obj);bad["events"].append(event)
            with self.assertRaises(ValueError):expected(bad)
        with self.assertRaises(ValueError):review(p,raw(c),"0"*64)
        c["refreshes"].append(c["refreshes"][0])
        with self.assertRaises(ValueError):review(p,raw(c),pin)

if __name__=="__main__":unittest.main()
