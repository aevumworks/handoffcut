"""Actual CLI publication and no-overwrite controls using only synthetic data."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gzip_verified_delivery import deliver

sha=lambda b:hashlib.sha256(b).hexdigest()


def check():
    content=b"abc"*100_000
    good=gzip.compress(content,mtime=0)
    empty=gzip.compress(b"",mtime=0)
    with TemporaryDirectory() as tmp:
        root=Path(tmp)/"Unicode 输入";root.mkdir();p=root/"source.gz";dest=root/"new output.bin"
        cases=[
            ("complete",good,content,0),("empty",empty,b"",0),("missing_trailer",good[:-1],content,1),
            ("header_only",good[:10],content,1),("wrong_hash",good,b"x"*len(content),1),
            ("wrong_extent",good,content[:-1],1),("multi_member",good+empty,content,1)]
        records=[]
        for name,raw,expected,code in cases:
            p.write_bytes(raw)
            q=subprocess.run([sys.executable,"-S","-B","-m","gzip_verified_delivery",str(p),"--out",str(dest),
                              "--require-decoded-sha256",sha(expected),"--require-decoded-bytes",str(len(expected))],
                             cwd=Path(__file__).resolve().parents[1],capture_output=True,timeout=30)
            assert q.returncode==code,(name,q.stderr)
            receipt=json.loads(q.stdout)
            assert receipt["published"]==(code==0)
            if code==0:
                assert dest.read_bytes()==expected;dest.unlink()
            else:assert not dest.exists()
            assert p.read_bytes()==raw and set(root.iterdir())=={p}
            records.append({"case":name,"exit":q.returncode,"published":receipt["published"]})
        # Existing destination, including one created precisely at publication.
        p.write_bytes(good);dest.write_bytes(b"owner")
        try:deliver(p,dest,sha(content),len(content))
        except FileExistsError:pass
        else:raise AssertionError("existing destination was not refused")
        assert dest.read_bytes()==b"owner";dest.unlink()
        native_link=os.link
        def raced(src,dst):
            Path(dst).write_bytes(b"concurrent")
            native_link(src,dst)
        with patch("gzip_verified_delivery.os.link",side_effect=raced):
            try:deliver(p,dest,sha(content),len(content))
            except FileExistsError:pass
            else:raise AssertionError("concurrent destination was not refused")
        assert dest.read_bytes()==b"concurrent" and p.read_bytes()==good and set(root.iterdir())=={p,dest}
        dest.unlink()
        with patch("gzip_verified_delivery.os.link",side_effect=OSError("unsupported link")):
            try:deliver(p,dest,sha(content),len(content))
            except OSError:pass
            else:raise AssertionError("unsupported hard links must fail closed")
        assert set(root.iterdir())=={p} and p.read_bytes()==good
    print(json.dumps({"cases":records,"existing_preserved":True,"concurrent_creator_preserved":True,
                      "stage_cleaned":True,"unsupported_link_refused":True,"decoded_bytes":len(content)},sort_keys=True,indent=2))
if __name__=="__main__":check()
