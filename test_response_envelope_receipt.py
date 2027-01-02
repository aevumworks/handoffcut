import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from response_envelope_receipt import classify

SCRIPT=Path(__file__).with_name("response_envelope_receipt.py")


class Envelope(unittest.TestCase):
    def test_distinct_failure_shapes(self):
        for raw,expected in [(b'', 'invalid_json'),(b'{"x":','invalid_json'),
                             (b'{"id":"x","id":"y"}','invalid_json'),
                             (b'{"error":{"message":"fixture"}}','provider_error'),
                             (b'{}','invalid_envelope'),(b'null','invalid_envelope')]:
            self.assertEqual(classify(200,raw,"responses")["outcome"],expected)
        self.assertEqual(classify(429,b'{"error":{}}',"responses")["outcome"],"http_error")
        for status,outcome in (("queued","pending"),("in_progress","pending"),("failed","terminal_failed"),
                               ("incomplete","terminal_incomplete"),("cancelled","terminal_cancelled")):
            r=classify(200,json.dumps(dict(id="r",object="response",status=status,output=[])).encode(),"responses")
            self.assertEqual(r["outcome"],outcome)
            self.assertFalse(r["has_content_envelope"])

    def test_chat_finish(self):
        def c(finish,content="x"):
            return classify(200,json.dumps(dict(id="c",object="chat.completion",choices=[dict(finish_reason=finish,message=dict(role="assistant",content=content))])).encode(),"chat")
        for f,label in (("stop","content_envelope"),("length","terminal_incomplete"),("content_filter","terminal_incomplete"),("tool_calls","tool_pending"),(None,"unknown_finish")):
            self.assertEqual(c(f)["outcome"],label)
        self.assertEqual(c("stop",None)["outcome"],"empty_output")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"body.json"
            cmd=[sys.executable,"-I","-S",str(SCRIPT),str(p),"--status","200","--kind","responses"]
            for data,expected in [(b'{"error":{"message":"fictional"}}',1),
                                  (b'{"id":"r","object":"response","status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"fixture"}]}]}',0)]:
                p.write_bytes(data)
                r=subprocess.run(cmd,capture_output=True)
                self.assertEqual(r.returncode,expected)
                self.assertEqual(p.read_bytes(),data)
            self.assertEqual(subprocess.run(cmd[:-3]+["999","--kind","responses"],capture_output=True).returncode,2)
