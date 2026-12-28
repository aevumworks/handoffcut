"""Decode one approved gzip member and create a new destination only after verification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

from gzip_delivery_receipt import review,MAX_COMPRESSED


def snapshot(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def deliver(source,dest,pin,size):
    # The final no-replace operation is the hard-link creation, not this check.
    if os.path.lexists(dest):raise FileExistsError("destination already exists")
    if not dest.parent.is_dir():raise ValueError("existing destination parent required")
    original=source.lstat()
    if not stat.S_ISREG(original.st_mode) or original.st_size>MAX_COMPRESSED:
        raise ValueError("ordinary bounded source required")
    stage=None
    outcome=None
    try:
        with source.open("rb") as inp:
            start=os.fstat(inp.fileno())
            if (not stat.S_ISREG(start.st_mode) or start.st_size>MAX_COMPRESSED
                    or original.st_size!=start.st_size
                    or (original.st_ino and start.st_ino and (original.st_dev,original.st_ino)!=(start.st_dev,start.st_ino))):
                raise ValueError("ordinary bounded source required")
            fd,name=tempfile.mkstemp(prefix=".gzip-delivery-",suffix=".tmp",dir=dest.parent)
            stage=Path(name)
            with os.fdopen(fd,"wb") as staged:
                def write(part):
                    if staged.write(part)!=len(part):raise OSError("short staged write")
                result=review(iter(lambda:inp.read(65536),b""),pin,size,write=write)
                if (snapshot(start)!=snapshot(os.fstat(inp.fileno()))
                        or snapshot(original)!=snapshot(source.lstat())):
                    raise ValueError("source changed during delivery")
                if not result["matched"]:
                    outcome={"published":False,"receipt":result}
                    return outcome
                staged.flush()
                os.fsync(staged.fileno())
        # Read the actual staged bytes separately, not just the decoder's view.
        digest=hashlib.sha256();written=0
        with stage.open("rb") as f:
            while part:=f.read(65536):
                written+=len(part)
                if written>size:raise ValueError("staged extent changed")
                digest.update(part)
        if written!=size or digest.hexdigest()!=pin:
            raise ValueError("staged bytes changed")
        # Atomic creation of the destination name on supporting filesystems.
        # If a concurrent creator won, link raises instead of replacing it.
        os.link(stage,dest)
        outcome={"published":True,"receipt":result,"verified_staged_bytes":written}
        return outcome
    finally:
        if stage is not None:
            try:stage.unlink(missing_ok=True)
            except OSError:
                if outcome is None:raise
                outcome["stage_cleanup_failed"]=True


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("--out",required=True,type=Path)
    p.add_argument("--require-decoded-sha256",required=True);p.add_argument("--require-decoded-bytes",required=True,type=int);a=p.parse_args()
    try:r=deliver(a.source,a.out,a.require_decoded_sha256,a.require_decoded_bytes)
    except (ValueError,OSError,TypeError):p.exit(2,"verified gzip delivery unavailable; no replacement attempted\n")
    print(json.dumps(r,sort_keys=True));return int(not r["published"])
if __name__=="__main__":raise SystemExit(main())
