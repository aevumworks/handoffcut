"""Synthetic TypeScript incremental/clean emit comparisons, no external code."""
import concurrent.futures
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def run(args,root):
    return subprocess.run(args,cwd=root,capture_output=True,text=True,timeout=60)


def compile_case(tsc,module,hops,direction):
    with tempfile.TemporaryDirectory(prefix="ts-emit-parity-") as td:
        d=Path(td)
        (d/"package.json").write_text(json.dumps({"type":"module" if module=="esm" else "commonjs"}))
        opts={"module":"nodenext","target":"es2022","lib":["es2022"],"types":[],"skipLibCheck":True,"incremental":True,"outDir":"out"}
        (d/"tsconfig.json").write_text(json.dumps({"compilerOptions":opts,"include":["*.ts"]}))
        type_src="export type Item = { value: number };\n"
        class_src="export class Item { value = 17; }\n"
        initial,final=(type_src,class_src) if direction=="promote" else (class_src,type_src)
        (d/"leaf.ts").write_text(initial)
        for i in range(hops):
            dep="leaf" if i==0 else f"barrel{i-1}"
            (d/f"barrel{i}.ts").write_text(f'import {{ Item }} from "./{dep}.js";\nexport {{ Item }};\n')
        first=run([tsc,"-p","."],d)
        (d/"leaf.ts").write_text(final)
        second=run([tsc,"-p","."],d)
        clean=run([tsc,"-p",".","--incremental","false","--outDir","clean"],d)
        paths=["leaf.js"]+[f"barrel{i}.js" for i in range(hops)]
        def files(folder):
            return {p:hashlib.sha256((d/folder/p).read_bytes()).hexdigest() for p in paths if (d/folder/p).is_file()}
        a,b=files("out"),files("clean")
        def runtime(folder):
            path=(d/folder/f"barrel{hops-1}.js").as_uri()
            script=f'import({json.dumps(path)}).then(m=>console.log(JSON.stringify([Object.hasOwn(m,"Item"),typeof m.Item]))).catch(()=>{{process.exitCode=1}})'
            p=run(["node","--input-type=module","-e",script],d)
            return {"exit":p.returncode,"result":json.loads(p.stdout) if p.returncode==0 else None}
        r1,r2=runtime("out"),runtime("clean")
        return {"module":module,"hops":hops,"direction":direction,"compile_exits":[first.returncode,second.returncode,clean.returncode],
                "different_files":sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)),
                "incremental_runtime":r1,"clean_runtime":r2}


def study(tsc):
    jobs=list(itertools.product(("cjs","esm"),(1,2,3),("promote","demote")))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(lambda j:compile_case(tsc,*j),jobs))
    return {"version":run([tsc,"--version"],Path.cwd()).stdout.strip(),"rows":rows}


if __name__=="__main__":
    print(json.dumps(study(sys.argv[1]),indent=2,sort_keys=True))
