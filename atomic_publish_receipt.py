"""A single pinned atomic replace in an exclusively owned, quiet directory.

Never deletes the target as a fallback or automatically retries.
Not a race-proof multi-writer transaction or crash-durability protocol.
"""
import hashlib
import os
from pathlib import Path
import re
import stat

MAX_BYTES=8*1024*1024


def fingerprint(path):
    path=Path(path)
    info=path.lstat()
    if (not stat.S_ISREG(info.st_mode)
            or getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)
            or info.st_size>MAX_BYTES or info.st_nlink!=1):
        raise ValueError("ordinary bounded single-link input required")
    with path.open("rb") as f:
        data=f.read(MAX_BYTES+1)
    if len(data)!=info.st_size or len(data)>MAX_BYTES:
        raise ValueError("input changed or exceeds bound")
    return hashlib.sha256(data).hexdigest()


def publish_once(staged,target,old_sha,new_sha):
    source=Path(staged);dest=Path(target)
    if (not all(isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) for x in (old_sha,new_sha))
            or old_sha==new_sha or source.resolve()==dest.resolve()
            or source.parent.resolve()!=dest.parent.resolve()):
        raise ValueError("separate sibling files and independent distinct pins required")
    if fingerprint(source)!=new_sha or fingerprint(dest)!=old_sha:
        raise ValueError("prepublication pins differ")
    try:
        os.replace(source,dest)
    except OSError as error:
        try:
            old_intact=fingerprint(dest)==old_sha
            stage_intact=fingerprint(source)==new_sha
        except (OSError,ValueError):
            old_intact=stage_intact=False
        return {"status":"blocked_preserved" if isinstance(error,PermissionError) and old_intact and stage_intact
                else "uncertain","old_intact":old_intact,"staged_intact":stage_intact,
                "new_observed":False,"retry_authorized":False}
    try:
        confirmed=not source.exists() and fingerprint(dest)==new_sha
    except (OSError,ValueError):
        confirmed=False
    return {"status":"published" if confirmed else "uncertain",
            "old_intact":False,"staged_intact":False,
            "new_observed":confirmed,"retry_authorized":False}
