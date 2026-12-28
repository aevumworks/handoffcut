"""Verify one complete gzip member and independently approved decoded bytes, read-only."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zlib

MAX_COMPRESSED=64*1024*1024
MAX_DECODED=64*1024*1024


def review(chunks,pin,size,*,write=None):
    if type(pin) is not str or not re.fullmatch("[0-9a-f]{64}",pin) or type(size) is not int or not 0<=size<=MAX_DECODED:
        raise ValueError("approved decoded digest and extent required")
    decoder=zlib.decompressobj(16+zlib.MAX_WBITS)
    observed=hashlib.sha256()
    n=raw=0
    reason=None
    for chunk in chunks:
        if type(chunk) is not bytes:raise ValueError("binary chunks required")
        raw+=len(chunk)
        if raw>MAX_COMPRESSED:raise ValueError("compressed byte budget")
        if reason:continue
        if decoder.eof and chunk:
            reason="trailing_or_multiple_members";continue
        try:part=decoder.decompress(chunk,size-n+1)
        except zlib.error:
            reason="invalid_gzip";continue
        n+=len(part);observed.update(part)
        if n>size:
            reason="decoded_extent_exceeded"
        elif decoder.unused_data:
            reason="trailing_or_multiple_members"
        elif decoder.unconsumed_tail:
            # With one extra output byte of budget this should only occur when
            # the approved decoded extent is already exceeded.
            reason="decoded_extent_exceeded"
        if reason is None and write is not None and part:
            write(part)
    if reason is None:
        if not decoder.eof:reason="incomplete_gzip"
        elif n!=size:reason="decoded_extent_changed"
        elif observed.hexdigest()!=pin:reason="decoded_digest_changed"
    return {"matched":reason is None,"reason":reason,"compressed_bytes":raw,"decoded_bytes_seen":n,
            "complete_single_member":decoder.eof and reason not in ("trailing_or_multiple_members","invalid_gzip","decoded_extent_exceeded")}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("gzip_file",type=Path)
    p.add_argument("--require-decoded-sha256",required=True);p.add_argument("--require-decoded-bytes",type=int,required=True);a=p.parse_args()
    try:
        with a.gzip_file.open("rb") as f:r=review(iter(lambda:f.read(65536),b""),a.require_decoded_sha256,a.require_decoded_bytes)
    except (ValueError,OSError,TypeError):p.exit(2,"gzip delivery evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
