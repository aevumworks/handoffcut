import hashlib
import json
import unittest
from pathlib import Path
from speech_publication_receipt import review
from speech_publication_replay import prior
ROOT=Path(__file__).resolve().parent
class PubTest(unittest.TestCase):
    def test_preserve_previous(self):
        original=prior()
        p={"status":"cancelled","previous_sha256":hashlib.sha256(original).hexdigest(),"pcm_sha256":None,"frames":None}
        self.assertTrue(review(p,original)["match"])
        self.assertFalse(review(p,b"new")["match"])
    def test_captured(self):
        a=json.loads((ROOT/"speech-publication-observed.json").read_text())
        self.assertTrue(a["mocked_openai"]);self.assertEqual(len(a["cases"]),8)
        self.assertEqual([x["scenario"] for x in a["cases"] if x["receipt"]["match"]],["completed"])
    def test_completed_pcm(self):
        import io,wave
        b=io.BytesIO();pcm=b"\x11\x00\x12\x00"
        with wave.open(b,"wb") as w:w.setparams((1,2,24000,0,"NONE","not compressed"));w.writeframes(pcm)
        plan={"status":"completed","previous_sha256":"0"*64,"pcm_sha256":hashlib.sha256(pcm).hexdigest(),"frames":2}
        self.assertTrue(review(plan,b.getvalue())["match"])
        self.assertFalse(review(plan,b.getvalue()[:-1])["match"])
        self.assertFalse(review({**plan,"frames":1},b.getvalue())["match"])
