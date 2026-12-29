"""Run a pinned native Gemini exporter on synthetic history, no login/model."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from markdown_tool_export_receipt import review

SHA="4fcbb5ea7039464359474ce1bacf724bb53453b022fe202631ea3e14af0f8e17"
SCRIPT=r"""
import {exportHistoryToFile} from "./historyExportUtils.ts";
const call=name=>({functionCall:{name,args:{count:3,label:"fixture"}}});
const response=name=>({functionResponse:{name,response:{result:"OK"}}});
const cases={
  sequential:[{role:"model",parts:[call("first")]},{role:"user",parts:[response("first")]},{role:"model",parts:[call("second")]},{role:"user",parts:[response("second")]}],
  parallel:[{role:"model",parts:[call("first"),call("second")]},{role:"user",parts:[response("first"),response("second")]}],
  text_then_tool:[{role:"model",parts:[{text:"working"},call("first")]},{role:"user",parts:[response("first")]}],
  tool_then_text:[{role:"model",parts:[call("first"),{text:"done"}]},{role:"user",parts:[response("first")]}],
  text_with_boundary:[{role:"model",parts:[{text:"working\n\n"},call("first")]},{role:"user",parts:[response("first")]}]
};
for(const [label,history] of Object.entries(cases)){
  await exportHistoryToFile({history,filePath:label+".json"});
  await exportHistoryToFile({history,filePath:label+".md"});
}
"""


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    a=p.parse_args()
    raw=a.source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:
        raise SystemExit("unsupported native source revision")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/"historyExportUtils.ts").write_bytes(raw)
        (root/"fixture.mjs").write_text(SCRIPT,encoding="utf-8")
        subprocess.run(["node","fixture.mjs"],cwd=root,check=True,timeout=20)
        results={}
        for f in sorted(root.glob("*.md")):
            source=f.with_suffix(".json").read_bytes()
            r=review(source,f.read_bytes(),hashlib.sha256(source).hexdigest())
            results[f.stem]={k:r[k] for k in ("matched","expected_turns","observed_turns","expected_tools","observed_tools","invalid_tool_blocks")}
        if set(k for k,v in results.items() if v["matched"])!={"sequential","text_with_boundary"} or len(results)!=5:
            raise SystemExit("unexpected native export observations")
        print(json.dumps({"native_source_sha256":SHA,"cases":results},sort_keys=True))


if __name__=="__main__":
    main()
