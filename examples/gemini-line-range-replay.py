"""Replay a pinned native Gemini file helper and independently check its line interval."""
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from line_page_receipt import review,sha

def main():
    if len(sys.argv)!=2:raise SystemExit("provide pinned native source directory")
    d=Path(sys.argv[1]).resolve()
    data=json.loads(subprocess.check_output(["node","--experimental-transform-types","--disable-warning=ExperimentalWarning",str(Path(__file__).with_name("gemini-line-range-native.mjs")),str(d)],timeout=30))
    rows=[]
    for r in data["rows"]:
        source=data["files"][r["file"]].encode()
        observation=json.dumps({"content":r["content"],"originalLineCount":r["total"],"linesShown":r["range"],"isTruncated":r["truncated"],"suggested_next":r["wrapper_next"]},sort_keys=True).encode()
        result=review(source,observation,sha(source),r["start"],r["end"])
        rows.append({"file":r["file"],"request_start":r["start"],"request_end":r["end"],**result})
    counts={"cases":len(rows),"exact_text":sum(r["selected_text_exact"] for r in rows),"match":sum(r["matched"] for r in rows),"continuation_differs":sum(not r["continuation_matches"] for r in rows)}
    if counts!={"cases":18,"exact_text":11,"match":5,"continuation_differs":13}:raise RuntimeError("native line matrix changed")
    print(json.dumps({"native_source_sha256":sha((d/"fileUtils.ts").read_bytes()),"counts":counts,"rows":rows},ensure_ascii=True,indent=2,sort_keys=True))
if __name__=="__main__":main()
