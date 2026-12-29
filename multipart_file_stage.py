"""Disk-backed, bounded, pinned multipart source snapshot. Does not send requests."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory

CHUNK=64*1024
MAX_SOURCE=512*1024*1024

@contextmanager
def stage(source,pin,offset,length,filename,media_type):
    if not isinstance(pin,str) or not re.fullmatch(r"[0-9a-f]{64}",pin):
        raise ValueError("explicit full source digest required")
    if type(offset) is not int or type(length) is not int or not 0<=offset<=MAX_SOURCE or not 0<=length<=MAX_SOURCE-offset:
        raise ValueError("bounded explicit range required")
    if not isinstance(filename,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}",filename):
        raise ValueError("plain explicit filename required")
    if not isinstance(media_type,str) or not re.fullmatch(r"[a-z0-9][a-z0-9.+-]{0,63}/[a-z0-9][a-z0-9.+-]{0,63}",media_type):
        raise ValueError("explicit media type required")
    source=Path(source)
    initial=source.lstat()
    if not stat.S_ISREG(initial.st_mode) or initial.st_size>MAX_SOURCE:
        raise ValueError("bounded ordinary source required")
    with TemporaryDirectory(prefix="handoffcut-multipart-") as tmp:
        staged=Path(tmp)/"payload"
        with source.open("rb") as f,staged.open("xb") as out:
            before=os.fstat(f.fileno())
            if (not stat.S_ISREG(before.st_mode) or not os.path.samestat(initial,before)
                    or before.st_size>MAX_SOURCE or offset+length>before.st_size):
                raise ValueError("source identity or range changed")
            digest=hashlib.sha256();position=0;selected=0
            while True:
                chunk=f.read(CHUNK)
                if not chunk:break
                digest.update(chunk)
                end=position+len(chunk)
                if end>MAX_SOURCE:raise ValueError("source budget exceeded")
                low=max(position,offset);high=min(end,offset+length)
                if high>low:
                    raw=memoryview(chunk)[low-position:high-position]
                    out.write(raw);selected+=len(raw)
                position=end
            after=os.fstat(f.fileno())
            if (position!=before.st_size or selected!=length or digest.hexdigest()!=pin
                    or (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns)):
                raise ValueError("source changed or approval digest differs")
        # Caller receives a read-only descriptor, positioned at the staged start.
        # Keep the context open through the request; no promise against hostile local processes.
        with staged.open("rb") as stream:
            if os.fstat(stream.fileno()).st_size!=length:raise ValueError("staged length mismatch")
            yield filename,stream,media_type
