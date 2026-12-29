"""Prepare an immutable, explicitly pinned small file tuple; no network or writes."""
import hashlib
import os
from pathlib import Path
import re
import stat

MAX_SNAPSHOT = 8 * 1024 * 1024


def prepare(source, pin, offset, length, filename, media_type):
    if not isinstance(pin,str) or not re.fullmatch(r"[0-9a-f]{64}",pin):
        raise ValueError("explicit full source digest required")
    if type(offset) is not int or type(length) is not int or not 0<=offset<=MAX_SNAPSHOT or not 0<=length<=MAX_SNAPSHOT-offset:
        raise ValueError("explicit bounded range required")
    if not isinstance(filename,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}",filename):
        raise ValueError("explicit plain ASCII filename required")
    if not isinstance(media_type,str) or not re.fullmatch(r"[a-z0-9][a-z0-9.+-]{0,63}/[a-z0-9][a-z0-9.+-]{0,63}",media_type):
        raise ValueError("explicit simple media type required")
    p=Path(source)
    initial=p.lstat()
    if not stat.S_ISREG(initial.st_mode) or initial.st_size>MAX_SNAPSHOT:
        raise ValueError("bounded ordinary source required")
    with p.open("rb") as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or not os.path.samestat(initial,before) or before.st_size>MAX_SNAPSHOT:
            raise ValueError("source identity changed")
        full=f.read(MAX_SNAPSHOT+1)
        after=os.fstat(f.fileno())
    if (len(full)>MAX_SNAPSHOT or len(full)!=before.st_size or
        (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns) or
        hashlib.sha256(full).hexdigest()!=pin or offset+length>len(full)):
        raise ValueError("source changed, wrong pin or unavailable range")
    # Immutable payload, independent of later file changes and cursors.
    return filename,full[offset:offset+length],media_type
