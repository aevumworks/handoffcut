import copy
import hashlib
import unittest

from turn_prefix_receipt import encode, review


class TurnPrefixReceipt(unittest.TestCase):
    def test_exact_boundaries(self):
        initial=[{"role":"user","parts":[{"text":"first"}]},
                 {"role":"model","parts":[{"text":"middle"}]},
                 {"role":"user","parts":[{"text":"last"}]}]
        tail=[{"role":"model","parts":[{"functionCall":{"name":"fixture","args":{"v":True}}}]},
              {"role":"user","parts":[{"functionResponse":{"name":"fixture","response":{"ok":1}}}]}]
        raw=encode({"schema":"handoffcut.turn-prefix.v1","initial":initial,"continuation":tail})
        pin=hashlib.sha256(raw).hexdigest()
        def run(first,second):
            return review(raw,encode({"requests":[first,second]}),pin)
        self.assertTrue(run(initial,initial+tail)["matched"])
        merged=[initial[1],{"role":"user","parts":[initial[0]["parts"][0],initial[2]["parts"][0]]}]
        self.assertFalse(run(initial,merged+tail)["matched"])
        self.assertEqual(run(initial,merged+tail)["continuation"]["first_difference"],0)
        self.assertFalse(run(initial,initial)["matched"])
        changed=copy.deepcopy(initial+tail);changed[3]["parts"][0]["functionCall"]["args"]["v"]=1
        self.assertFalse(run(initial,changed)["matched"])
        self.assertFalse(run(merged,initial+tail)["first"]["matched"])
        with self.assertRaises(ValueError):
            review(raw,encode({"requests":[initial,initial+tail]}),"0"*64)
        with self.assertRaises(ValueError):
            review(raw,b'{"requests":[],"requests":[]}',pin)


if __name__=="__main__":unittest.main()
