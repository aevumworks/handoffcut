import unittest
from gemini_content_boundary import accept


class BoundaryTests(unittest.TestCase):
    def test_order(self):
        first={"role":"user","parts":[{"text":"first"}]}
        mid={"role":"model","parts":[{"text":"mid"}]}
        second={"role":"user","parts":[{"text":"second"}]}
        expected=[first,mid,second]
        self.assertTrue(accept(expected,expected)["matched"])
        self.assertFalse(accept(expected,[mid,{"role":"user","parts":first["parts"]+second["parts"]}])["matched"])
        self.assertFalse(accept(expected,[second,mid,first])["matched"])

    def test_typed_payload(self):
        def turn(v):return {"role":"model","parts":[{"function_call":{"name":"f","args":{"v":v}}}]}
        self.assertFalse(accept([turn(True)],[turn(1)])["matched"])
        self.assertFalse(accept([turn([])],[turn("")])["matched"])
        self.assertTrue(accept([turn({"a":1,"b":2})],[turn({"b":2,"a":1})])["matched"])


    def test_cli(self):
        import tempfile,pathlib,subprocess,sys,json,hashlib
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);a=p/"approved.json";b=p/"actual.json"
            expected=[{"role":"user","parts":[{"text":"before"}]},
                      {"role":"model","parts":[{"text":"mid"}]},
                      {"role":"user","parts":[{"text":"after"}]}]
            a.write_text(json.dumps(expected),encoding="utf-8")
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            for actual,digest,code in [(expected,pin,0),(expected[::-1],pin,1),(expected,"0"*64,2)]:
                b.write_text(json.dumps(actual),encoding="utf-8")
                q=subprocess.run([sys.executable,"-S","-B","gemini_content_boundary.py",str(a),digest,str(b)],
                                 capture_output=True,text=True)
                self.assertEqual(q.returncode,code,q.stderr)


if __name__=="__main__":unittest.main()
