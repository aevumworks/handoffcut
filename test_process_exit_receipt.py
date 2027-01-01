import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from process_exit_receipt import review

class ProcessExitTests(unittest.TestCase):
    def test_observed_exit_is_not_drain(self):
        self.assertEqual(review(0,'timeout',None,True,False)['status'],'exit_observed_wait_incomplete')
        self.assertEqual(review(7,'returned',7,True,False)['status'],'exit_confirmed_output_incomplete')
        self.assertTrue(review(7,'returned',7,True,True)['matches'])
    def test_exit_code_identity(self):
        self.assertEqual(review(7,'returned',0,False,False)['status'],'exit_code_mismatch')
        with self.assertRaises(ValueError):review(True,'returned',1,False,False)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'evidence.json'
            raw=json.dumps({'expected_exit':0,'wait_status':'timeout','returned_exit':None,'drain_required':True,'drain_complete':False}).encode()
            p.write_bytes(raw)
            cmd=[sys.executable,'-S','-B',str(Path(__file__).with_name('process_exit_receipt.py')),str(p)]
            out=subprocess.run(cmd,capture_output=True)
            self.assertEqual(out.returncode,1);self.assertEqual(json.loads(out.stdout)['status'],'exit_observed_wait_incomplete')
            self.assertEqual(p.read_bytes(),raw)
