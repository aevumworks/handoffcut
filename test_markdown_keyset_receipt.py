import json
import unittest
from pathlib import Path
from markdown_keyset_receipt import review
ROOT=Path(__file__).resolve().parent
class KeysetTest(unittest.TestCase):
    def test_actual(self):
        r=json.loads((ROOT/"markdown-keyset-observed.json").read_text())
        self.assertEqual(len(r["cases"]),64)
        wrong=missing=0
        for x in r["cases"]:
            y=review(x["data"],x["output"])
            self.assertEqual(y["match"],x["match"])
            self.assertEqual(y["missing"],x["missing"])
            wrong+=not y["match"];missing+=len(y["missing"])
        self.assertEqual((wrong,missing),(56,108))
    def test_controls(self):
        a=[{"a,b":"MARK_0_0_END"},{"a":"MARK_1_0_END","b":"MARK_1_1_END"}]
        self.assertTrue(review(a,"- MARK_0_0_END\n- MARK_1_0_END\n- MARK_1_1_END")["match"])
        self.assertFalse(review(a,"| MARK_0_0_END | MARK_1_0_END | MARK_1_1_END |")["match"])
        self.assertEqual(review(a,"MARK_0_0_END MARK_0_0_END")["duplicate"],["MARK_0_0_END"])
        with self.assertRaises(ValueError):review([{"x":"MARK_0_0_END","y":"MARK_0_0_END"}],"")
    def test_cli(self):
        import hashlib,subprocess,sys,tempfile
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/"plan.json";o=d/"observed.md"
            p.write_text('[{"key":"MARK_0_0_END"}]',encoding="utf8")
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B",str(ROOT/"markdown_keyset_receipt.py"),str(p),str(o),"--require-plan-sha256",pin]
            for text,code in (("MARK_0_0_END",0),("nothing",1)):
                o.write_text(text,encoding="utf8")
                self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,code)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
