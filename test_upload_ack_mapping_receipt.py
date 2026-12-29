import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from upload_ack_mapping_receipt import review,sha


def raw(x):return json.dumps(x,sort_keys=True).encode()


class UploadAckMappingTests(unittest.TestCase):
    def setUp(self):
        self.p=raw({"input_ids":["a","b","c"]})
        self.ref={"a":"file-1","b":"file-2"}
    def check(self,caller,final=None):
        return review(self.p,raw({"trace_complete":True,"reference":self.ref,"caller_at_return":caller,
                                  "caller_final":caller if final is None else final}),sha(self.p))
    def test_exact_and_partial_prefix(self):
        self.assertTrue(self.check(self.ref)["matched"])
        self.assertEqual(self.check({"a":"file-1"})["missing_mappings"],1)
        self.assertFalse(self.check({"a":"file-2","b":"file-1"})["matched"])
        self.assertEqual(self.check({"a":"file-2","b":"file-1"})["different_object_ids"],2)
        self.assertFalse(self.check(self.ref,{**self.ref,"c":"file-3"})["caller_journal_stable"])
        self.assertFalse(self.check(self.ref)["retry_authorized"])
    def test_unknown_duplicate_unavailable(self):
        for caller in ({"z":"file-1"},{"a":"file-1","b":"file-1"},{"a":42}):
            with self.assertRaises(ValueError):self.check(caller)
        with self.assertRaises(ValueError):review(self.p,b'{"trace_complete":false}',sha(self.p))
        with self.assertRaises(ValueError):review(self.p,b'{}',"0"*64)
    def test_actual_cli_pin_and_no_input_object_disclosure(self):
        with TemporaryDirectory() as td:
            a=Path(td)/"approved.json";b=Path(td)/"observed.json"
            a.write_bytes(self.p)
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("upload_ack_mapping_receipt.py")),
                 str(a),str(b),"--require-roster-sha256",sha(self.p)]
            for caller,code in ((self.ref,0),({"a":"file-2","b":"file-1"},1),({},1)):
                b.write_bytes(raw({"trace_complete":True,"reference":self.ref,"caller_at_return":caller,"caller_final":caller}))
                r=subprocess.run(cmd,capture_output=True,timeout=10)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertNotIn(b"file-1",r.stdout+r.stderr)
                self.assertEqual(a.read_bytes(),self.p)
            b.write_bytes(b'{"trace_complete":true,"reference":{},"reference":{},"caller_at_return":{},"caller_final":{}}')
            self.assertEqual(subprocess.run(cmd,capture_output=True,timeout=10).returncode,2)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True,timeout=10).returncode,2)
