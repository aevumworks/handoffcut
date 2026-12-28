import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

def row(i):
    r={"index":i,"audio_id":f"fictional-{i}","continuation_id":f"fictional-{i}","finish_reason":"stop","expires_at":1700000100+i}
    text=f"fictional-{i}"
    audio=bytes([i,0,1,2])
    return dict(r,transcript_sha256=hashlib.sha256(text.encode()).hexdigest(),audio_sha256=hashlib.sha256(audio).hexdigest(),audio_bytes=len(audio)),dict(r,transcript=text,audio_base64=base64.b64encode(audio).decode())
a,b=zip(*[row(i) for i in range(2)])
a=list(a);b=list(b)
with TemporaryDirectory() as d:
    p=Path(d)/"approved.json";q=Path(d)/"observed.json"
    p.write_text(json.dumps(a));pin=hashlib.sha256(p.read_bytes()).hexdigest()
    cases=[("exact",list(reversed(b)),0),("missing",[],1),
           ("terminal_clear",[dict(b[0],finish_reason=""),b[1]],1),
           ("owner_swap",[dict(b[0],audio_id=b[1]["audio_id"]),b[1]],1),
           ("truncated_data",[dict(b[0],audio_base64=""),b[1]],1),
           ("expired_omitted",[dict(b[0],expires_at=0),b[1]],1),
           ("continuation_missing",[dict(b[0],continuation_id=""),b[1]],1),
           ("transcript_change",[dict(b[0],transcript="changed"),b[1]],1),
           ("duplicate",[b[0],b[0]],2),
           ("noncanonical",[dict(b[0],audio_base64="YR=="),b[1]],2)]
    for name,rows,code in cases:
        q.write_text(json.dumps(rows))
        r=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("audio-choice-receipt.py")),str(p),str(q),"--require-approved-sha256",pin],capture_output=True)
        assert r.returncode==code,(name,r.stdout,r.stderr)
print("10 audio choice receipt CLI controls passed")
