import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from multipart_field_receipt import review
from multipart_file_contract import compile_contract, CHUNK_SIZE

def digest(b):
    return hashlib.sha256(b).hexdigest()

class MultipartFileContractTests(unittest.TestCase):
    def test_explicit_ranges_and_receiver_digests(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"源 fixture.bin"
            data=bytes(range(251))*(CHUNK_SIZE//251+3)
            p.write_bytes(data);pin=digest(data)
            for offset,length in ((0,len(data)),(7,len(data)-7),(CHUNK_SIZE-3,9),(len(data),0),(3,0)):
                c=compile_contract(p,pin,offset,length,"batch")
                expected=digest(data[offset:offset+length])
                self.assertEqual(c["files"],{"file":[expected]})
                self.assertTrue(review(c,{"fields":{"purpose":["batch"]},"files":{"file":[expected]}})["matched"])
                self.assertFalse(review(c,{"fields":{"purpose":["batch"]},"files":{"file":["0"*64]}})["matched"])
                self.assertFalse(review(c,{"fields":{"purpose":["wrong"]},"files":{"file":[expected]}})["matched"])
                self.assertFalse(review(c,{"fields":{"purpose":["batch"]},"files":{}})["matched"])
            whole=compile_contract(p,pin,0,len(data),"batch")
            suffix=compile_contract(p,pin,7,len(data)-7,"batch")
            self.assertNotEqual(whole,suffix)
            self.assertEqual(digest(p.read_bytes()),pin)

    def test_refuse_wrong_pins_and_ranges(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture";p.write_bytes(b"abc")
            for pin,offset,length in (("0"*64,0,3),(digest(b"abc"),-1,1),(digest(b"abc"),2,2),(digest(b"abc"),True,1),(digest(b"abc"),1,False)):
                with self.assertRaises(ValueError):
                    compile_contract(p,pin,offset,length,"batch")
            self.assertEqual(p.read_bytes(),b"abc")

    def test_cli_output_compatible_and_pinned(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture";p.write_bytes(b"prefix\nbody")
            args=[sys.executable,"-B","-m","multipart_file_contract",str(p),"--require-source-sha256",digest(p.read_bytes()),"--offset","7","--length","4","--purpose","batch"]
            r=subprocess.run(args,capture_output=True,timeout=10)
            self.assertEqual(r.returncode,0,r.stderr)
            c=json.loads(r.stdout)
            self.assertEqual(c["files"],{"file":[digest(b"body")]})
            self.assertNotIn("prefix",r.stdout.decode())
            contract=Path(d)/"approved.json";contract.write_bytes(r.stdout)
            capture=Path(d)/"capture.json"
            accept=[sys.executable,"-S","-B","-m","multipart_field_receipt",str(contract),str(capture),"--require-contract-sha256",digest(r.stdout)]
            capture.write_text(json.dumps({"fields":{"purpose":["batch"]},"files":{"file":[digest(b"body")]}}))
            good=subprocess.run(accept,capture_output=True,timeout=10)
            self.assertEqual(good.returncode,0,good.stderr);self.assertTrue(json.loads(good.stdout)["matched"])
            capture.write_text(json.dumps({"fields":{"purpose":["batch"]},"files":{"file":[digest(b"prefix\nbody")]}}))
            wrong=subprocess.run(accept,capture_output=True,timeout=10)
            self.assertEqual(wrong.returncode,1,wrong.stderr);self.assertFalse(json.loads(wrong.stdout)["matched"])
            bad=subprocess.run(args+["--length","5"],capture_output=True,timeout=10)
            self.assertEqual(bad.returncode,2)
            self.assertFalse(bad.stdout)
            self.assertEqual(p.read_bytes(),b"prefix\nbody")
