"""Offline, bounded completion receipt; no retries, API calls or remote rollback."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from poll_deadline_receipt import bounded, read

MAX_RECEIVER_BYTES = 64 * 1024 * 1024
MAX_SIZE = 2**53 - 1

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None

def ident(value):
    return isinstance(value, str) and re.fullmatch("[A-Za-z0-9_-]{1,128}", value) is not None

def size(value):
    return type(value) is int and 0 <= value <= MAX_SIZE

def shape(value, keys):
    return isinstance(value, dict) and set(value) == set(keys.split())

def review(contract_raw, observed_raw, receiver_bytes, pin):
    if not digest(pin) or sha(contract_raw) != pin:
        raise ValueError("contract pin mismatch")
    c, o = bounded(contract_raw), bounded(observed_raw)
    if not shape(c, "upload_id file_id bytes sha256") or not ident(c["upload_id"]) or not ident(c["file_id"]) or not size(c["bytes"]) or not digest(c["sha256"]):
        raise ValueError("contract shape")
    if not shape(o, "capture_complete completion_request completion_status upload receiver_request receiver_status sdk_outcome"):
        raise ValueError("observation shape")
    if type(o["capture_complete"]) is not bool or o["sdk_outcome"] not in ("returned", "validation_error", "unknown"):
        raise ValueError("explicit coverage/outcome required")
    for key in ("completion_status", "receiver_status"):
        if type(o[key]) is not int or not 100 <= o[key] <= 599:
            raise ValueError("HTTP status")
    for key in ("completion_request", "receiver_request"):
        r = o[key]
        if not shape(r, "method path") or any(not isinstance(v, str) or len(v)>1024 for v in r.values()):
            raise ValueError("request shape")
    u = o["upload"]
    if not isinstance(u,dict) or not isinstance(u.get("file"),dict):
        raise ValueError("raw completion object required")
    f = u["file"]
    n = f.get("bytes")
    declaration = ("missing" if "bytes" not in f else
                   "unknown" if n is None else
                   "invalid" if not size(n) else
                   "exact" if n == c["bytes"] else "mismatch")
    completion_route = o["completion_request"] == {"method":"POST","path":f"/v1/uploads/{c['upload_id']}/complete"}
    completion_linked = (completion_route and o["completion_status"] == 200 and
                         u.get("id") == c["upload_id"] and u.get("object") == "upload" and
                         u.get("status") == "completed" and size(u.get("bytes")) and u["bytes"] == c["bytes"] and
                         f.get("id") == c["file_id"] and f.get("object") == "file")
    receiver_route = o["receiver_request"] == {"method":"GET","path":f"/v1/files/{c['file_id']}/content"}
    if receiver_bytes is not None and (not isinstance(receiver_bytes,bytes) or len(receiver_bytes)>MAX_RECEIVER_BYTES):
        raise ValueError("receiver byte budget")
    receiver_hash = None if receiver_bytes is None else sha(receiver_bytes)
    receiver_exact = None if receiver_bytes is None else (
        receiver_route and o["receiver_status"]==200 and len(receiver_bytes)==c["bytes"] and receiver_hash==c["sha256"])
    valid_meta = completion_linked and declaration in ("exact","unknown")
    return {"matched":o["capture_complete"] and valid_meta and receiver_exact is True,
            "contract_sha256":pin,"observation_sha256":sha(observed_raw),
            "completion_metadata_valid":valid_meta,"nested_size_declaration":declaration,
            "completion_identity_matches":completion_linked,"receiver_bytes_match":receiver_exact,
            "receiver_sha256":receiver_hash,"sdk_outcome":o["sdk_outcome"],
            "scope":"admitted capture and supplied receiver bytes only; not an instruction to retry, delete, or accept provider-side execution"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract",type=Path);p.add_argument("observed",type=Path);p.add_argument("--receiver",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try:
        receiver=None
        if a.receiver is not None:
            with a.receiver.open("rb") as f:receiver=f.read(MAX_RECEIVER_BYTES+1)
        result=review(read(a.contract),read(a.observed),receiver,a.require_contract_sha256)
    except (OSError,ValueError,TypeError,RecursionError):
        p.exit(2,"invalid or unpinned completion evidence\n")
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
