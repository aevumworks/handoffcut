import hashlib,json
from pathlib import Path
import subprocess,sys,tempfile,unittest
from json_field_presence_receipt import review


class PresenceTests(unittest.TestCase):
    def test_leaf_absence_is_not_null_or_missing_parent(self):
        c={"schema":"handoffcut.json-field-presence.v1","checks":[
            {"path":["input",0,"breakpoint","ttl"],"state":"absent"},
            {"path":["input",1,"breakpoint"],"state":"null"},
            {"path":["input",2,"breakpoint","ttl"],"state":"string","value":"30m"}]}
        good={"input":[{"breakpoint":{"mode":"explicit"}},{"breakpoint":None},{"breakpoint":{"ttl":"30m"}}]}
        self.assertTrue(review(c,good)["matched"])
        for first,state in [({"breakpoint":{"ttl":None}},"null"),({},"parent_unavailable"),
                            ({"breakpoint":None},"parent_unavailable"),({"breakpoint":{"ttl":"12h"}},"string")]:
            altered={"input":[first,*good["input"][1:]]}
            r=review(c,altered)
            self.assertFalse(r["matched"])
            self.assertEqual(r["checks"][0]["observed"],state)
            self.assertEqual(r["matched_count"],2)
        self.assertFalse(review(c,{"input":[good["input"][0],{},good["input"][2]]})["matched"])

    def test_typed_path_and_contract_refusals(self):
        c={"schema":"handoffcut.json-field-presence.v1","checks":[{"path":["x",0],"state":"null"}]}
        self.assertTrue(review(c,{"x":[None]})["matched"])
        self.assertFalse(review(c,{"x":{"0":None}})["matched"])
        for bad in [{"path":["x",True],"state":"null"},{"path":["x",0],"state":"absent"},
                    {"path":["x"],"state":"string"},{"path":["x"],"state":"null","value":"bad"}]:
            with self.assertRaises(ValueError):
                review(dict(c,checks=[bad]),{})

    def test_cli_tristate_and_redaction(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); c=root/"contract"; b=root/"body"
            c.write_text(json.dumps({"schema":"handoffcut.json-field-presence.v1","checks":[{"path":["v"],"state":"string","value":"fictional-value"}]}))
            pin=hashlib.sha256(c.read_bytes()).hexdigest()
            b.write_text('{"v":"fictional-value"}')
            args=[sys.executable,"-B","json_field_presence_receipt.py",str(c),str(b),"--require-contract-sha256",pin]
            result=subprocess.run(args,capture_output=True,text=True)
            self.assertEqual(result.returncode,0)
            self.assertNotIn("fictional-value",result.stdout)
            b.write_text('{"v":null}')
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,1)
            b.write_text('{"v":null,"v":null}')
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)

if __name__=="__main__":
    unittest.main()
