import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from multipart_file_stage import stage,CHUNK,MAX_SOURCE

class DiskStageTests(unittest.TestCase):
    def test_cross_chunk_exact_snapshot_and_cleanup(self):
        with TemporaryDirectory() as tmp:
            src=Path(tmp)/"source.bin"
            raw=b"X"*(CHUNK-5)+b"0123456789"+b"Y"*CHUNK
            src.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            for offset,length in ((CHUNK-5,10),(0,len(raw)),(len(raw),0)):
                src.write_bytes(raw)
                with stage(src,pin,offset,length,"approved.bin","application/octet-stream") as (name,f,kind):
                    saved=Path(f.name);self.assertTrue(saved.is_file())
                    self.assertFalse(f.writable())
                    self.assertEqual((name,kind),("approved.bin","application/octet-stream"))
                    src.write_bytes(b"new unrelated synthetic source")
                    self.assertEqual(f.read(),raw[offset:offset+length])
                    f.seek(0);self.assertEqual(f.read(),raw[offset:offset+length])
                self.assertFalse(saved.exists());self.assertTrue(f.closed)
            src.write_bytes(raw)
            try:
                with stage(src,pin,0,1,"one.bin","application/octet-stream") as (_,f,_):
                    saved=Path(f.name);raise RuntimeError("caller failed")
            except RuntimeError:pass
            self.assertFalse(saved.exists());self.assertTrue(f.closed)
            self.assertEqual(src.read_bytes(),raw)
    def test_refusals(self):
        with TemporaryDirectory() as tmp:
            src=Path(tmp)/"source.bin";src.write_bytes(b"abc")
            pin=hashlib.sha256(b"abc").hexdigest()
            for wrong,a,b,name,mime in [
                ("0"*64,0,3,"a.bin","application/octet-stream"),
                (pin,0,4,"a.bin","application/octet-stream"),
                (pin,True,1,"a.bin","application/octet-stream"),
                (pin,0,MAX_SOURCE+1,"a.bin","application/octet-stream"),
                (pin,0,1,"../bad","application/octet-stream"),(pin,0,1,"a.bin","x\ny")]:
                with self.assertRaises(ValueError):
                    with stage(src,wrong,a,b,name,mime):self.fail("unexpected admission")
            self.assertEqual(src.read_bytes(),b"abc")
