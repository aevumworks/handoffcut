"""Apply the existing independently approved audio-choice receipt to native evidence."""
import base64,hashlib,importlib.util,json,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location("audio_choice",Path(__file__).resolve().parents[2]/"audio-choice-receipt.py")
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

def observed(row):
    return {"index":row["Index"],"audio_id":row["AudioID"],"continuation_id":row["HandoffID"],
            "finish_reason":row["Finish"],"expires_at":row["Expires"],"transcript":row["Transcript"],"audio_base64":row["Data"]}

def approval(i):
    audio="AAAA"
    return {"index":i,"audio_id":f"audio_fixture_{i}","continuation_id":f"audio_fixture_{i}",
            "finish_reason":"stop","expires_at":1700000000+i,
            "transcript_sha256":hashlib.sha256(f"case{i}-complete".encode()).hexdigest(),
            "audio_sha256":hashlib.sha256(base64.b64decode(audio)).hexdigest(),"audio_bytes":3}

def review(data):
    counts={"histories":0,"chunks":0,"choices":0,"native_accepted":0,"direct_accepted":0,
            "native_finish_matches":0,"native_audio_id_matches":0,"native_continuation_matches":0,
            "native_transcript_matches":0,"native_data_matches":0,"native_expiry_matches":0}
    keys={f"{n}:{late}:{rev}" for n in (1,2,3) for late in ("true","false") for rev in ("true","false")}
    if set(data["cases"])!=keys or set(data["controls"])!=keys or set(data["chunks"])!=keys:raise ValueError("history roster")
    for key in sorted(keys):
        n,late,_=key.split(":");n=int(n);chunks=4 if late=="true" else 3
        if data["chunks"][key]!=chunks:raise ValueError("chunk count")
        a=[approval(i) for i in range(n)]
        got=mod.compare(a,[observed(r) for r in data["cases"][key]])
        direct=mod.compare(a,[observed(r) for r in data["controls"][key]])
        if not direct["accepted"] or got["missing"] or got["extra"]:raise ValueError("identity or direct control")
        counts["histories"]+=1;counts["chunks"]+=chunks;counts["choices"]+=n
        counts["native_accepted"]+=int(got["accepted"]);counts["direct_accepted"]+=int(direct["accepted"])
        for field,label in (("finish_reason","finish"),("audio_id","audio_id"),("continuation_id","continuation"),("transcript_sha256","transcript"),("audio_sha256","data"),("expires_at","expiry")):
            counts["native_"+label+"_matches"]+=n-got["differences"][field]
    return counts
if __name__=="__main__":print(json.dumps(review(json.loads(Path(sys.argv[1]).read_text())),indent=2,sort_keys=True))
