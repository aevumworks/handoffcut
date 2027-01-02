"""Reproduce two policy reversals and verify newly generated optimal traces."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent


def run():
    cases=json.loads((ROOT/"schedule-demo-cases.json").read_bytes())
    results=[]
    with tempfile.TemporaryDirectory() as folder:
        for case in cases:
            name=case["name"]
            p=ROOT/(name+"-plan.json")
            pin=case["plan_sha256"]
            assert hashlib.sha256(p.read_bytes()).hexdigest()==pin
            def call(script,path):
                args=[sys.executable,"-I","-S",str(ROOT/script),str(p),str(path),"--plan-sha256",pin]
                proc=subprocess.run(args,capture_output=True,check=False)
                return proc.returncode,json.loads(proc.stdout)
            for policy in ("unique","path"):
                code,result=call("small_schedule_receipt.py",ROOT/(name+"-"+policy+".json"))
                assert result["feasible"] and result["makespan"]==case[policy]
                assert result["optimum"]==case["optimum"]
                assert code==int(case[policy]!=case["optimum"])
            target=Path(folder)/(name+"-optimal.json")
            code,r=call("small_schedule_witness.py",target)
            assert code==0 and r["published"] and r["makespan"]==case["optimum"]
            saved=target.read_bytes()
            assert saved==(ROOT/(name+"-optimal.json")).read_bytes()
            code,r=call("small_schedule_receipt.py",target)
            assert code==0 and r["optimal"]
            code,r=call("small_schedule_witness.py",target)
            assert code==2 and not r["published"] and target.read_bytes()==saved
            results.append({"case":name,"unique":case["unique"],"path":case["path"],
                            "optimal":case["optimum"],"exclusive_publish":True})
    return results


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
