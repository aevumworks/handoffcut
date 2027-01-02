"""Deterministic, no-dependency replay kit."""
from io import BytesIO
from pathlib import Path
import zipfile

FILES=("LICENSE","gemini_content_boundary.py","gemini_content_trial.py",
       "gemini-content-full-3111.json","gemini-content-full-3120.json",
       "gemini-content-trial-observed.json","GEMINI-CONTENT-BOUNDARY.md")


def build():
    root=Path(__file__).resolve().parent
    out=BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
        for name in sorted(FILES):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,(root/name).read_bytes(),compress_type=zipfile.ZIP_STORED)
        info=zipfile.ZipInfo("README.txt",(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16
        z.writestr(info,b"Run python -S -B gemini_content_trial.py.\nPreviously captured local SDK payloads: no SDK, client, key, network, or inference.\nCompare the output with gemini-content-trial-observed.json.\n",compress_type=zipfile.ZIP_STORED)
    return out.getvalue()


if __name__=="__main__":
    import sys
    sys.stdout.buffer.write(build())
