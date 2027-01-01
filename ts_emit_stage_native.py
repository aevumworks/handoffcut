"""Test force-built output and removed modules on only generated local fixtures."""
import concurrent.futures
import itertools
import json
from pathlib import Path
import sys
import tempfile
from ts_emit_parity_native import run
from ts_emit_parity_receipt import review,snapshot
from ts_emit_stage import stage


def case(tsc,module,remove):
    with tempfile.TemporaryDirectory(prefix="ts-force-stage-") as td:
        d=Path(td)
        (d/"package.json").write_text(json.dumps({"type":"module" if module=="esm" else "commonjs"}))
        opts={"module":"nodenext","target":"es2022","lib":["es2022"],"types":[],"skipLibCheck":True,"incremental":True,"outDir":"out"}
        (d/"tsconfig.json").write_text(json.dumps({"compilerOptions":opts,"include":["*.ts"]}))
        (d/"leaf.ts").write_text("export type Item = { value:number };\n")
        (d/"inner.ts").write_text('export { Item } from "./leaf.js";\n')
        (d/"outer.ts").write_text('export { Item } from "./inner.js";\n')
        if remove:(d/"retired.ts").write_text("export const retired = 19;\n")
        first=run([tsc,"-p","."],d)
        (d/"leaf.ts").write_text("export class Item { value = 17; }\n")
        if remove:(d/"retired.ts").unlink()
        second=run([tsc,"-p","."],d)
        before=snapshot(d/"out")
        force=run([tsc,"-b","--force"],d)
        clean=run([tsc,"-p",".","--incremental","false","--outDir","clean"],d)
        plan={"javascript":snapshot(d/"clean")}
        forced=review(plan,d/"out")
        old=snapshot(d/"out")
        staged=stage(plan,d/"out",d/"stage")
        return {"module":module,"removed_source":remove,"exits":[first.returncode,second.returncode,force.returncode,clean.returncode],
                "incremental_changed":sorted(k for k,v in plan["javascript"].items() if before.get(k)!=v),
                "forced_changed":forced["changed"],"forced_extra":forced["unexpected"],
                "stage_matches":staged["matched"],"stage_excluded":staged["excluded_unapproved_js"],
                "candidate_unchanged":snapshot(d/"out")==old}


if __name__=="__main__":
    tsc=sys.argv[1]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(lambda x:case(tsc,*x),itertools.product(("cjs","esm"),(False,True))))
    print(json.dumps({"version":run([tsc,"--version"],Path.cwd()).stdout.strip(),"rows":rows},sort_keys=True,indent=2))
