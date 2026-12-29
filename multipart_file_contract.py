"""Compile a pinned ordinary source byte range into a multipart receiver contract."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat

from multipart_field_receipt import sha, valid_digest

MAX_BYTES = 8 * 1024 * 1024 * 1024
CHUNK_SIZE = 64 * 1024


def compile_contract(source, pin, offset, length, purpose, file_field="file"):
    if not valid_digest(pin) or type(offset) is not int or type(length) is not int:
        raise ValueError("explicit source pin and byte range required")
    if not 0 <= offset <= MAX_BYTES or not 0 <= length <= MAX_BYTES - offset:
        raise ValueError("byte range outside budget")
    if not isinstance(purpose, str) or not purpose or not isinstance(file_field, str) or not file_field:
        raise ValueError("explicit purpose and file field required")
    # The selected ordinary trusted local file is never modified or uploaded.
    p = Path(source)
    initial = p.lstat()
    if not stat.S_ISREG(initial.st_mode) or initial.st_size > MAX_BYTES:
        raise ValueError("ordinary bounded source required")
    whole = hashlib.sha256()
    selected = hashlib.sha256()
    count = 0
    with p.open("rb") as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or not os.path.samestat(initial, before) or before.st_size > MAX_BYTES:
            raise ValueError("source identity changed")
        if offset + length > before.st_size:
            raise ValueError("range outside source")
        while data := f.read(CHUNK_SIZE):
            end = count + len(data)
            if end > MAX_BYTES:
                raise ValueError("source byte budget")
            whole.update(data)
            lo, hi = max(count, offset), min(end, offset + length)
            if lo < hi:
                selected.update(data[lo - count:hi - count])
            count = end
        after = os.fstat(f.fileno())
    if (count != before.st_size
            or (before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            or whole.hexdigest() != pin):
        raise ValueError("source bytes changed or wrong pin")
    # Existing receiver format; no authorization is conferred by the digest.
    return {
        "schema": "handoffcut.multipart-fields.v1",
        "fields": {"purpose": [sha(purpose)]},
        "files": {file_field: [selected.hexdigest()]},
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--require-source-sha256", required=True)
    p.add_argument("--offset", required=True, type=int)
    p.add_argument("--length", required=True, type=int)
    p.add_argument("--purpose", required=True)
    p.add_argument("--file-field", default="file")
    a = p.parse_args()
    try:
        result = compile_contract(a.source, a.require_source_sha256, a.offset, a.length, a.purpose, a.file_field)
    except (ValueError, OSError, UnicodeError, OverflowError):
        p.exit(2, "explicit multipart file intent unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
