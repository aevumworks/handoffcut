import gzip
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gzip_delivery_receipt import review
sha=lambda x:hashlib.sha256(x).hexdigest()
def check():
    valid=gzip.compress(b"abc",mtime=0)
    empty=gzip.compress(b"",mtime=0)
    truncated=valid[:-1]
    controls=[(valid,b"abc",True,None),(empty,b"",True,None),(valid[:10],b"abc",False,"incomplete_gzip"),
              (truncated,b"abc",False,"incomplete_gzip"),(valid+empty,b"abc",False,"trailing_or_multiple_members"),
              (valid+b"tail",b"abc",False,"trailing_or_multiple_members"),
              (valid[:-8]+bytes([valid[-8]^1])+valid[-7:],b"abc",False,"invalid_gzip"),
              (valid,b"abd",False,"decoded_digest_changed"),(valid,b"ab",False,"decoded_extent_exceeded"),
              (valid,b"abcd",False,"decoded_extent_changed")]
    cuts=0
    for raw,expected,matched,reason in controls:
        for i in range(len(raw)+1):
            r=review([raw[:i],raw[i:]],sha(expected),len(expected))
            assert r["matched"]==matched,(i,r)
            assert r["reason"]==reason,(i,r,reason)
            cuts+=1
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"delivery.gz"
        for raw,expected,code in ((valid,b"abc",0),(truncated,b"abc",1),(valid,b"ab",1)):
            p.write_bytes(raw)
            r=subprocess.run([sys.executable,"-S","-B","-m","gzip_delivery_receipt",str(p),
                              "--require-decoded-sha256",sha(expected),"--require-decoded-bytes",str(len(expected))],capture_output=True,
                              cwd=Path(__file__).resolve().parents[1])
            assert r.returncode==code and p.read_bytes()==raw
    print(f"{cuts} single-cut checks and 3 CLI controls")
if __name__=="__main__":check()
