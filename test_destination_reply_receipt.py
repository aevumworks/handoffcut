import hashlib
import json
import unittest
from destination_reply_receipt import review

class ReplyScopeTests(unittest.TestCase):
    def run_case(self,rows,complete=True,run="r"):
        c=json.dumps({"run_id":"r","targets":["T1","T2"]}).encode()
        o=json.dumps({"run_id":run,"complete":complete,"deliveries":rows}).encode()
        return review(c,o,hashlib.sha256(c).hexdigest())
    def test_coverage(self):
        a={"id":"a","target":"T1","kind":"final"};b={"id":"b","target":"T2","kind":"final"}
        self.assertEqual(self.run_case([a,b])["status"],"matched")
        self.assertEqual(self.run_case([b,a])["status"],"matched")
        self.assertEqual(self.run_case([a,{**b,"target":"parent"}])["missing_target_ordinals"],[1])
        self.assertEqual(self.run_case([a,{**b,"kind":"acknowledgment"}])["status"],"differs")
        self.assertEqual(self.run_case([a,b],False)["status"],"unverified")
    def test_invalid(self):
        a={"id":"a","target":"T1","kind":"final"}
        with self.assertRaises(ValueError):self.run_case([a,a])
        with self.assertRaises(ValueError):self.run_case([a],run="other")
        with self.assertRaises(ValueError):self.run_case([a],complete=1)
        with self.assertRaises(ValueError):review(b"{}",b"{}","0"*64)
