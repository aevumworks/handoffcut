"""Replay a pinned native Gemini file helper and independently check its line interval."""
import copy
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from line_page_receipt import review,review_sequence,sha

def main():
    if len(sys.argv) not in (2,3) or len(sys.argv)==3 and sys.argv[2]!="--sequence":raise SystemExit("provide pinned native source directory [--sequence]")
    d=Path(sys.argv[1]).resolve()
    data=json.loads(subprocess.check_output(["node","--experimental-transform-types","--disable-warning=ExperimentalWarning",str(Path(__file__).with_name("gemini-line-range-native.mjs")),str(d)],timeout=30))
    if len(sys.argv)==3:
        source=data["files"]["page"].encode()
        def page(r):
            return {"start_line":r["start"],"end_line":r["end"],"page_limit":2000,
                    "observation":{"content":r["content"],"originalLineCount":r["total"],"linesShown":r["range"],"isTruncated":r["truncated"],"suggested_next":r["wrapper_next"]}}
        a,b=[page(r) for r in data["rows"] if r["file"]=="page"]
        corrected=copy.deepcopy(b)
        corrected["observation"]["suggested_next"]=None
        cases=[
            ("actual_two_pages",[a,b],True),
            ("counterfactual_corrected_hint",[a,corrected],True),
            ("counterfactual_duplicate_first_missing_last",[a,a],True),
            ("counterfactual_last_only",[corrected],True),
            ("counterfactual_reordered_exact_pages",[corrected,a],True),
            ("counterfactual_capture_incomplete",[a,corrected],False),
        ]
        results={}
        for label,pages,complete in cases:
            roster=json.dumps({"capture_complete":complete,"pages":pages},sort_keys=True).encode()
            results[label]=review_sequence(source,roster,sha(source))
        checks={k:(r["verified_lines"],r["duplicate_lines"],r["continuation_mismatches"],r["matched"]) for k,r in results.items()}
        if checks!={"actual_two_pages":(2001,0,1,False),"counterfactual_corrected_hint":(2001,0,0,True),
                    "counterfactual_duplicate_first_missing_last":(2000,2000,0,False),"counterfactual_last_only":(1,0,0,False),
                    "counterfactual_reordered_exact_pages":(2001,0,0,True),"counterfactual_capture_incomplete":(2001,0,0,False)}:
            raise RuntimeError("native composition changed")
        print(json.dumps({"native_source_sha256":sha((d/"fileUtils.ts").read_bytes()),"cases":results},ensure_ascii=True,indent=2,sort_keys=True))
        return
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
