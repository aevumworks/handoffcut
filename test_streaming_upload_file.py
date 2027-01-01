import asyncio,hashlib,json,tempfile,unittest
from pathlib import Path
from streaming_upload_file import opened_upload

class TestStreamingUpload(unittest.TestCase):
    def test_owned_handle(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"file";p.write_bytes(b"source")
            with opened_upload(p,"out.jsonl","application/json") as tup:
                handle=tup[1]
                self.assertEqual((tup[0],tup[2],handle.read()),("out.jsonl","application/json",b"source"))
            self.assertTrue(handle.closed)
            with self.assertRaises(asyncio.CancelledError):
                with opened_upload(p,"out") as tup:
                    handle=tup[1];raise asyncio.CancelledError()
            self.assertTrue(handle.closed)
            self.assertEqual(p.read_bytes(),b"source")
    def test_invalid(self):
        for name in ("","a/b","a\\b","a\n"):
            with self.subTest(name=name),self.assertRaises(ValueError):
                with opened_upload("unused",name):pass
    def test_native_evidence(self):
        raw=Path(__file__).with_name("streaming-upload-observed.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),"644f83e9857760de07eccbb83f710b7f2d370ce0f88d69ecb46693dc6892a925")
        rows=json.loads(raw);self.assertEqual(len(rows),12)
        self.assertEqual({(r["sdk"],r["kind"],r["mode"]) for r in rows},
            {(v,k,m) for v in ("3.76.1","3.77.0") for k in ("sync","async") for m in ("path","tuple","stream")})
        for r in rows:
            self.assertEqual(r["bytes"],32*1024*1024)
            self.assertEqual(r["payload_sha256"],"e09320c5b00b34bb704802136c599a95b3996332ba84d7c7f21112b6231b6bd0")
            if r["mode"]=="stream":self.assertLess(r["peak_traced_bytes"],8*1024*1024)
            else:self.assertGreater(r["peak_traced_bytes"],30*1024*1024)
