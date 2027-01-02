"""Package fixed native captured attempts and fictional approved byte source."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
def encoded(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode("ascii")
def build(output):
    names=("retry_payload_receipt.py","retry_payload_kit_demo.py","LICENSE")
    files={n:(ROOT/n).read_bytes() for n in names}
    files["approved.bin"]=bytes(range(256))*1024
    cases={}
    for version,baseline in (("3761","streaming-upload-retry-3761-observed.json"),("3770","streaming-upload-retry-observed.json")):
        for kind,path in (("stable",baseline),("mutation",f"streaming-upload-mutation-{version}-observed.json")):
            doc=json.loads((ROOT/path).read_bytes())
            for c in doc["cases"]:
                name=f"{version}-{kind}-{c['mode']}-{c['fault']}-{c.get('policy','live')}.json"
                files[name]=encoded(c["attempts"])
                if kind=="mutation":result=c["receipt"]
                else:result=dict(accepted=True,wrong_attempts=[],complete_transmissions=1 if c["fault"]=="write" else 2,
                                 last_complete=True,remote_effect_known=False)
                cases[name]=result
    files["README.txt"]=b"""Offline upload payload retry receipt; Python 3.10+ only.
Extract and run: python -I -S retry_payload_kit_demo.py
24 actual local mock-transport traces from SDK 3.76.1 and 3.77.0.
The independent 256 KiB source is fictional; no user data or credentials.
Eight stable-source traces and eight frozen-source mutation controls pass;
eight live-source mutation traces fail. No network or native SDK needed
to compare captured byte prefixes. This does NOT replay a live request or
establish remote effects, deduplication, or safe retries. All file bytes
are pinned in manifest.json. The source scripts for native observations
are in the HandoffCut repository's streaming_upload_*_native.py files.
"""
    files["manifest.json"]=encoded(dict(cases=cases,sha256={n:hashlib.sha256(v).hexdigest() for n,v in sorted(files.items())}))
    with ZipFile(output,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
        for n,b in sorted(files.items()):
            i=ZipInfo(n,date_time=(1980,1,1,0,0,0));i.compress_type=ZIP_DEFLATED;i.external_attr=0o100644<<16
            z.writestr(i,b,compress_type=ZIP_DEFLATED,compresslevel=9)
if __name__=="__main__":build(Path(sys.argv[1]))
