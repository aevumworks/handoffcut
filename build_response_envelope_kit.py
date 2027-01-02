"""Build standalone replay kit from exact mock-delivered fictional body bytes."""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile
from response_envelope_fixtures import fixtures

ROOT=Path(__file__).resolve().parent

def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    files={}
    cases=[]
    for kind in ("chat","responses"):
        for name,status,body,want in fixtures(kind):
            filename=f"{kind}-{name}.body"
            files[filename]=body
            cases.append(dict(kind=kind,case=name,file=filename,sha256=sha(body),status=status,outcome=want))
    captured={}
    for version in ("376","377"):
        for prefix in ("response-envelope-","response-envelope-gate-"):
            name=prefix+version+"-observed.json"
            raw=(ROOT/name).read_bytes()
            files[name]=raw;captured[name]=sha(raw)
    manifest=json.dumps(dict(cases=cases,captures=captured),indent=2,sort_keys=True).encode()+b"\n"
    files["manifest.json"]=manifest
    pin=sha(manifest)
    readme=f"""# Response body admission, without installing an SDK

These 22 small raw HTTP body fixtures are exactly the fictional bytes sent
by our local mock transport. Four captured observation files record the
previous two real SDK versions and both preparation paths (88 request
observations). This download replays already-recorded observations; it
does not make 88 new SDK requests. Python 3.10+ standard library only,
no network or credentials.

Run in an empty extracted directory:

    python -S -B response_envelope_demo.py --manifest-sha256 {pin}

Expected: accepted true, 22 body cases, 88 captured verdicts, two admitted
completed-text envelope cases. The output is classification, not validation
of model answer correctness. To inspect individual raw samples:

    python -I -S response_envelope_receipt.py responses-whitespace.body --status 200 --kind responses
    python -I -S response_envelope_receipt.py responses-success.body --status 200 --kind responses
    python -I -S response_envelope_receipt.py responses-envelope_error.body --status 200 --kind responses

Expected exit codes 1, 0, 1. No requests are retried. The optional
response_envelope_gate.py wrapper needs an installed SDK and application-owned
client; never send arbitrary captured bodies back to a live service.
No secret or real provider content is included.
"""
    files["README.md"]=readme.encode()
    for name in ("LICENSE","response_envelope_receipt.py","response_envelope_gate.py","response_envelope_demo.py"):
        files[name]=(ROOT/name).read_bytes()
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.create_system=3;info.external_attr=0o100644<<16
            z.writestr(info,data)
    return out.getvalue()


if __name__=="__main__":
    with Path(sys.argv[1]).open("xb") as f:
        f.write(build())
