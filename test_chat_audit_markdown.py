import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from chat_audit_markdown import render,verify,turn_slices,DECODER

def pin(raw):return hashlib.sha256(raw).hexdigest()
class AuditTests(unittest.TestCase):
    def test_unknown_parts_precision_unicode_and_reserved_syntax(self):
        raw=(' [ {"role":"model","parts":[{"text":"文字 ``` **Tool Command**:"},'
             '{"functionCall":{"name":"x","args":{"decimal":1.0000000000000000001,"large":999999999999999999999999999999}}},'
             '{"inlineData":{"mimeType":"application/example","data":"AA=="}}]},'
             '{"role":"user","parts":[{"text":"literal \\\\u0060 and <script>"}]} ] ').encode()
        md=render(raw,pin(raw))
        self.assertIn(b'1.0000000000000000001',md)
        self.assertIn(b'999999999999999999999999999999',md)
        self.assertIn(b'\\u0060\\u0060\\u0060',md)
        # Independently parse the two exact fenced objects.
        blocks=md.decode().split("```json\n")[1:]
        self.assertEqual(len(blocks),2)
        self.assertEqual([DECODER.decode(b.split("\n```\n")[0]) for b in blocks],
                         [DECODER.decode(s) for s in turn_slices(raw,pin(raw))])
        self.assertTrue(verify(raw,pin(raw),md)["matched"])
        self.assertFalse(verify(raw,pin(raw),md.replace(b'1.0000000000000000001',b'1.0'))["matched"])
    def test_reject_malformed_or_unpinned(self):
        for raw in (b'[{"x":1,"x":2}]',b'[{"n":NaN}]',b'[{},]',b'[1]',b'[] trailing'):
            with self.assertRaises(ValueError):render(raw,pin(raw))
        with self.assertRaises(ValueError):render(b'[]',"0"*64)
    def test_empty_and_unchanged_input(self):
        raw=b'[]';self.assertEqual(verify(raw,pin(raw),render(raw,pin(raw)))["expected_turns"],0)
        with TemporaryDirectory() as d:
            src=Path(d)/"approved.json";out=Path(d)/"audit.md";src.write_bytes(b'[{"parts":[]}]')
            selected=pin(src.read_bytes())
            cmd=[sys.executable,"-S","-B","chat_audit_markdown.py"]
            a=subprocess.run(cmd+["render",str(src),"--require-source-sha256",selected],capture_output=True)
            self.assertEqual(a.returncode,0);out.write_bytes(a.stdout)
            b=subprocess.run(cmd+["verify",str(src),"--require-source-sha256",selected,"--delivered",str(out)],capture_output=True)
            self.assertEqual(b.returncode,0);self.assertTrue(json.loads(b.stdout)["matched"])
            self.assertEqual(pin(src.read_bytes()),selected)
if __name__=="__main__":unittest.main()
