import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from replay_field_receipt import review,sha,field_sha


class Checks(unittest.TestCase):
    def test_bound_fields_and_wrong_owner(self):
        a={"role":"assistant","tool_calls":[{"id":"call-A"}],"reasoning_content":"fiction-A"}
        b={"role":"assistant","tool_calls":[{"id":"call-B"}],"reasoning":"fiction-B"}
        c={"schema":"handoffcut.tool-replay-fields.v1","turns":[
            {"call_ids":["call-A"],"fields":{"reasoning_content":sha("fiction-A")}},
            {"call_ids":["call-B"],"fields":{"reasoning":sha("fiction-B")}}]}
        self.assertTrue(review(c,[a,b])["matched"])
        for bad in [[b,a],[a],[{**a,"reasoning_content":"fiction-B"},b],
                    [a,{**b,"reasoning":"fiction-A"}],
                    [a,b,{"role":"assistant","reasoning":"fiction-B"}],
                    [a,{**b,"reasoning":"fiction-B","reasoning_content":"fiction-B"}]]:
            self.assertFalse(review(c,bad)["matched"])
        with self.assertRaises(ValueError):review(c,[a,a])

    def test_same_value_is_not_global_identity(self):
        field={"reasoning_content":sha("same")}
        c={"schema":"handoffcut.tool-replay-fields.v1","turns":[{"call_ids":["a","b"],"fields":field},{"call_ids":["c"],"fields":field}]}
        messages=[{"role":"assistant","tool_calls":[{"id":k} for k in ids],"reasoning_content":"same"} for ids in [("a","b"),("c",)]]
        self.assertTrue(review(c,messages)["matched"])
        self.assertFalse(review(c,list(reversed(messages)))["matched"])

    def test_ordered_opaque_blocks(self):
        blocks=[{"type":"thinking","signature":"fixture"},{"type":"redacted_thinking","data":"marker"}]
        c={"schema":"handoffcut.tool-replay-fields.v1","turns":[{"call_ids":["A"],"fields":{"thinking_blocks":field_sha("thinking_blocks",blocks)}}]}
        m={"role":"assistant","tool_calls":[{"id":"A"}],"thinking_blocks":blocks}
        self.assertTrue(review(c,[m])["matched"])
        self.assertTrue(review(c,[{**m,"thinking_blocks":[dict(reversed(list(x.items()))) for x in blocks]}])["matched"])
        self.assertFalse(review(c,[{**m,"thinking_blocks":list(reversed(blocks))}])["matched"])
        self.assertFalse(review(c,[{**m,"thinking_blocks":blocks[:1]}])["matched"])
        self.assertFalse(review(c,[m,{"role":"assistant","thinking_blocks":blocks}])["matched"])
        with self.assertRaises(ValueError):review(c,[{**m,"thinking_blocks":"invalid"}])

    def test_cli_pins_and_duplicate_json(self):
        c={"schema":"handoffcut.tool-replay-fields.v1","turns":[]}
        with tempfile.TemporaryDirectory() as d:
            cpath=Path(d)/"contract.json";mpath=Path(d)/"captured.json"
            content=json.dumps(c).encode();cpath.write_bytes(content);mpath.write_text("[]")
            pin=hashlib.sha256(content).hexdigest()
            def run(h):
                return subprocess.run([sys.executable,"-S","-B",str(Path(__file__).resolve().parents[1]/"replay_field_receipt.py"),str(cpath),str(mpath),"--require-contract-sha256",h],capture_output=True,text=True)
            self.assertEqual(run(pin).returncode,0)
            self.assertEqual(run("0"*64).returncode,2)
            mpath.write_text('[{"role":"assistant","reasoning":"fiction","reasoning":"other"}]')
            self.assertEqual(run(pin).returncode,2)
            mpath.write_text('[{"role":"assistant","reasoning":"fiction"}]')
            failed=run(pin);self.assertEqual(failed.returncode,1)
            self.assertNotIn("fiction",failed.stdout)

if __name__=="__main__":unittest.main()
