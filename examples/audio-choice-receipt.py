"""Compare delivered audio choice records against a pinned independent contract."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re

LIMIT=8*1024*1024
FIELDS={"index","audio_id","continuation_id","finish_reason","expires_at"}
DIGESTS={"transcript_sha256","audio_sha256","audio_bytes"}


def read(path,pin=None):
    with path.open("rb") as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT or (pin is not None and hashlib.sha256(raw).hexdigest()!=pin):
        raise ValueError("file budget or pin mismatch")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate key")
            out[k]=v
        return out
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique)


def checked(rows,expected):
    if type(rows) is not list or not (0<len(rows)<=128 if expected else len(rows)<=128):
        raise ValueError("choice count budget")
    result={}
    for row in rows:
        if type(row) is not dict or set(row)!=FIELDS|(DIGESTS if expected else {"transcript","audio_base64"}):
            raise ValueError("choice schema")
        i=row["index"]
        if type(i) is not int or not 0<=i<128 or i in result or type(row["expires_at"]) is not int or row["expires_at"]<0:
            raise ValueError("invalid or duplicate choice")
        for key in ("audio_id","continuation_id","finish_reason"):
            if type(row[key]) is not str or len(row[key])>4096:
                raise ValueError("invalid metadata")
        if expected:
            if not all(row[k] for k in ("audio_id","continuation_id","finish_reason")) or row["expires_at"]<=0:
                raise ValueError("incomplete approval")
            if not all(isinstance(row[k],str) and re.fullmatch("[0-9a-f]{64}",row[k]) for k in ("transcript_sha256","audio_sha256")) or type(row["audio_bytes"]) is not int or not 0<=row["audio_bytes"]<=LIMIT:
                raise ValueError("invalid approval")
            result[i]=row
        else:
            if type(row["transcript"]) is not str or type(row["audio_base64"]) is not str:
                raise ValueError("invalid payload")
            audio=base64.b64decode(row["audio_base64"],validate=True)
            if base64.b64encode(audio).decode()!=row["audio_base64"]:
                raise ValueError("noncanonical base64")
            result[i]={k:row[k] for k in FIELDS}
            result[i].update(transcript_sha256=hashlib.sha256(row["transcript"].encode("utf8")).hexdigest(),
                             audio_sha256=hashlib.sha256(audio).hexdigest(),audio_bytes=len(audio))
    return result


def compare(expected,actual):
    a,b=checked(expected,True),checked(actual,False)
    differences={k:sum(a[i][k]!=b[i][k] for i in a.keys()&b.keys()) for k in sorted((FIELDS|DIGESTS)-{"index"})}
    missing=len(a.keys()-b.keys());extra=len(b.keys()-a.keys())
    return {"expected_choices":len(a),"observed_choices":len(b),"missing":missing,"extra":extra,
            "differences":differences,"accepted":not(missing or extra or any(differences.values()))}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:r=compare(read(a.approved,a.require_approved_sha256),read(a.observed))
    except (OSError,ValueError,TypeError):p.exit(2,"invalid or unavailable audio-choice evidence\n")
    print(json.dumps(r,sort_keys=True))
    return 0 if r["accepted"] else 1


if __name__=="__main__":
    raise SystemExit(main())
