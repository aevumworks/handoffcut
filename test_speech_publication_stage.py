import hashlib
import tempfile
import unittest
from pathlib import Path
from speech_publication_stage import publish
from speech_publication_receipt import review
class StageTest(unittest.TestCase):
    def test_all_split_points(self):
        pcm=bytes(range(16));pin=hashlib.sha256(pcm).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for i in range(len(pcm)+1):
                path=root/f"test-{i}.wav"
                r=publish([("pcm",pcm[:i]),("pcm",pcm[i:]),("done","completed")],path,pin,8)
                self.assertTrue(r["published"]);self.assertTrue(review({"status":"completed","previous_sha256":"0"*64,"pcm_sha256":pin,"frames":8},path.read_bytes())["match"])
            self.assertFalse(list(root.glob(".speech-stage-*")))
    def test_no_publish(self):
        pcm=b"\x10\x00\x20\x00";pin=hashlib.sha256(pcm).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);target=root/"new.wav";old=root/"last-good.wav";old.write_bytes(b"prior")
            failures=[
                ([("pcm",pcm),("done",status)],pin) for status in ("cancelled","failed","incomplete","error")
            ]+[
                ([("pcm",pcm)],pin),([("done","completed")],pin),
                ([("pcm",pcm),("done","completed"),("pcm",b"")],pin),
                ([("pcm",pcm),("done","completed")],"0"*64),
                ([("pcm",pcm[:-1]),("done","completed")],pin),
                ([("pcm",pcm+b"\x00"),("done","completed")],pin)]
            for events,digest in failures:
                with self.assertRaises(ValueError):publish(events,target,digest,2)
                self.assertFalse(target.exists());self.assertEqual(old.read_bytes(),b"prior")
                self.assertFalse(list(root.glob(".speech-stage-*")))
            with self.assertRaises(FileExistsError):publish([("pcm",pcm),("done","completed")],old,pin,2)
            self.assertEqual(old.read_bytes(),b"prior")
    def test_iterator_exception(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            def events():
                yield ("pcm",b"\x10\x00")
                raise RuntimeError("local mock disconnect")
            with self.assertRaises(RuntimeError):publish(events(),root/"output.wav","0"*64,1)
            self.assertEqual(list(root.iterdir()),[])
    def test_race_and_cli(self):
        import json,subprocess,sys
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);target=root/"new.wav";pcm=b"\x01\x00";pin=hashlib.sha256(pcm).hexdigest()
            def events():
                yield ("pcm",pcm)
                target.write_bytes(b"other writer")
                yield ("done","completed")
            with self.assertRaises(FileExistsError):publish(events(),target,pin,1)
            self.assertEqual(target.read_bytes(),b"other writer")
            self.assertFalse(list(root.glob(".speech-stage-*")))
            raw=json.dumps([["pcm",pcm.hex()],["done","completed"]]).encode()
            plan=root/"events.json";plan.write_bytes(raw);new=root/"cli.wav"
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("speech_publication_stage.py")),str(plan),str(new),"--require-events-sha256",hashlib.sha256(raw).hexdigest(),"--pcm-sha256",pin,"--frames","1"]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
