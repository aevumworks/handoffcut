"""Real npm under a child-only file-size cap; all files and HOME are fictional."""
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from npm_edit_candidate_receipt import review,sha,emit_package_candidate

def run():
    npm=shutil.which("npm")
    if not npm:raise ValueError("npm unavailable")
    rows=[]
    for kind in ("package","scope-registry"):
        for n in (5,120):
            for limit in (None,4096):
                for staged in (False,True):
                    with tempfile.TemporaryDirectory(prefix="fictional-npm-edit-") as folder:
                        root=Path(folder);original=root/"original";original.mkdir()
                        path=original/("package.json" if kind=="package" else "npmrc")
                        if kind=="package":
                            data=json.dumps({"name":"fictional","version":"1.0.0","description":"x"*(n*45)},indent=2).encode()+b"\n"
                            plan={"kind":kind,"key":"license","value":"MIT"}
                        else:
                            data="".join(f"@scope{i}:registry=https://npm.example.invalid/\n" for i in range(n)).encode()
                            plan={"kind":kind,"key":"fetch-retries","value":"5"}
                        path.write_bytes(data)
                        work=root/"candidate" if staged else original
                        work.mkdir(exist_ok=True);dest=work/path.name
                        if staged:dest.write_bytes(data)
                        home=root/"home";home.mkdir();cache=root/"cache";cache.mkdir();globalrc=root/"empty-global";globalrc.touch()
                        userrc=dest if kind=="scope-registry" else root/"empty-user";userrc.touch(exist_ok=True)
                        env={"PATH":os.environ["PATH"],"HOME":str(home),"TMPDIR":str(root),
                            "NPM_CONFIG_USERCONFIG":str(userrc),"NPM_CONFIG_GLOBALCONFIG":str(globalrc),
                            "NPM_CONFIG_CACHE":str(cache),"NPM_CONFIG_OFFLINE":"true","NPM_CONFIG_AUDIT":"false",
                            "NPM_CONFIG_FUND":"false","NPM_CONFIG_UPDATE_NOTIFIER":"false"}
                        cmd=[npm,"pkg","set","license=MIT"] if kind=="package" else [npm,"config","set","--userconfig",str(dest),"fetch-retries=5"]
                        def cap():
                            if limit:resource.setrlimit(resource.RLIMIT_FSIZE,(limit,limit))
                        r=subprocess.run(cmd,cwd=work,env=env,preexec_fn=cap,capture_output=True,timeout=20)
                        got=dest.read_bytes();current=path.read_bytes()
                        result=review(data,current,got,plan,r.returncode,sha(data))
                        failed=n==120 and limit is not None
                        if (r.returncode!= (229 if failed else 0) or result["candidate_ready"]!=(staged and not failed)
                            or result["original_preserved"]!=staged or (failed and len(got)!=4096)):
                            raise ValueError("unexpected capped npm behavior")
                        rows.append({"kind":kind,"size":n,"file_size_limit":limit,"staged":staged,"producer_exit":r.returncode,
                            "before_bytes":len(data),"candidate_bytes":len(got),
                            "original_preserved":result["original_preserved"],"candidate_ready":result["candidate_ready"],
                            "candidate_parseable":result["candidate_parseable"],"approved_change_only":result["approved_change_only"]})
    precision=[]
    for token, expected_token in (("9007199254740993","9007199254740992"),
                                   ("1.00000000000000001","1"),("0.125","0.125")):
        with tempfile.TemporaryDirectory(prefix="fictional-npm-number-") as d:
            root=Path(d);home=root/"home";home.mkdir()
            cache=root/"cache";cache.mkdir();globalrc=root/"empty-global";globalrc.touch()
            userrc=root/"empty-user";userrc.touch()
            original=root/"approved.json"; work=root/"candidate";work.mkdir()
            raw=('{"name":"fictional","version":"1.0.0","x-number":'+token+'}').encode()
            original.write_bytes(raw);candidate=work/"package.json";candidate.write_bytes(raw)
            env={"PATH":os.environ["PATH"],"HOME":str(home),"TMPDIR":str(root),
                 "NPM_CONFIG_USERCONFIG":str(userrc),"NPM_CONFIG_GLOBALCONFIG":str(globalrc),
                 "NPM_CONFIG_CACHE":str(cache),"NPM_CONFIG_OFFLINE":"true","NPM_CONFIG_AUDIT":"false",
                 "NPM_CONFIG_FUND":"false","NPM_CONFIG_UPDATE_NOTIFIER":"false"}
            r=subprocess.run([npm,"pkg","set","license=MIT"],cwd=work,env=env,capture_output=True,timeout=20)
            got=candidate.read_bytes()
            # Capture the actual emitted numeric token, not a float round-trip.
            import re
            after=re.search(rb'"x-number"\s*:\s*([^,}\s]+)',got).group(1).decode()
            result=review(raw,original.read_bytes(),got,{"kind":"package","key":"license","value":"MIT"},r.returncode,sha(raw))
            if r.returncode!=0 or after!=expected_token or result["candidate_ready"]!=(token==expected_token) or not result["original_preserved"]:
                raise ValueError("unexpected precision behavior")
            emitted=emit_package_candidate(raw,{"kind":"package","key":"license","value":"MIT"},sha(raw))
            expected=raw[:-1]+b',"license":"MIT"}'
            if emitted!=expected:raise ValueError("byte-preserving candidate changed unrelated bytes")
            precision.append({"exact_emitter_matches":emitted==expected,"before":token,"after":after,"producer_exit":r.returncode,
                              "original_preserved":result["original_preserved"],"candidate_ready":result["candidate_ready"]})
    return {"cases":len(rows),"node":subprocess.check_output(["node","-v"],text=True).strip(),
            "npm":subprocess.check_output([npm,"-v"],text=True).strip(),"rows":rows,"precision":precision}


if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
