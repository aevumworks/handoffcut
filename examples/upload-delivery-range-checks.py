"""Exhaustive small receiver coverage controls independent of range arithmetic."""
import hashlib
import itertools
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from upload_delivery_receipt import review

def enc(x):return json.dumps(x,sort_keys=True).encode()
payload=b"abcdefgh";sha=hashlib.sha256(payload).hexdigest()
contract=enc({"session":"demo","size":len(payload),"sha256":sha});pin=hashlib.sha256(contract).hexdigest()
count=0
for bits in itertools.product((False,True),repeat=len(payload)):
    indexes={i for i,b in enumerate(bits) if b}
    for complete,finalized,hash_match in itertools.product((False,True),repeat=3):
        obs={"session":"demo","trace_complete":True,"outcome":"success","reported_error":None,
             "attempts":[{"command":"upload, finalize","offset":0,"size":8,"status":200,"upload_status":"final"}],
             "receiver":{"session":"demo","coverage_complete":complete,"finalized":finalized,
                         "ranges":[[i,1] for i in reversed(sorted(indexes))],"object_sha256":sha if hash_match else "0"*64}}
        result=review(contract,enc(obs),pin)
        expect=complete and indexes==set(range(8)) and hash_match
        assert result["matched"]==(expect and finalized)
        assert result["receiver_bytes_exact"]==(expect if complete else None)
        assert result["receiver_missing_bytes"]==(8-len(indexes) if complete else None)
        count+=1
print(f"{count} independent receiver byte-set controls")
