"""Deterministic standalone Node evidence-review kit, no dependency installation."""
import argparse,io,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
FILES=["LICENSE","memory_evidence_receipt.mjs","ranked_section_receipt.mjs",
       "examples/vendor-byteboundary/LICENSE","examples/vendor-byteboundary/literal_preview_window.mjs",
       *["examples/memory-evidence-demo/"+n+".json" for n in ("plan","matching","missing","wrongSource","incomplete")],
       "examples/memory-evidence-demo/USAGE.txt"]
def build():
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
        for n in sorted(FILES):
            info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16
            z.writestr(info,(ROOT/n).read_bytes())
    return out.getvalue()
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output",type=Path);a=p.parse_args()
    with a.output.open("xb") as f:f.write(build())
