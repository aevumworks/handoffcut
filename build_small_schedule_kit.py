"""Build deterministic, standalone schedule demo with declared synthetic inputs."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

from small_schedule_example import plan,schedule
from small_schedule_witness import generate

ROOT=Path(__file__).resolve().parent


def encoded(val):
    return (json.dumps(val,sort_keys=True,indent=2,ensure_ascii=True)+"\n").encode("ascii")


def build(output):
    names=("small_schedule_receipt.py","small_schedule_witness.py","small_schedule_demo.py")
    files={name:(ROOT/name).read_bytes() for name in names}
    cases=[]
    for name,durations,unique,path,optimal in (
        ("path-wins",[1,3,2,2,4],7,6,6),
        ("unique-wins",[1,5,3,2,5],8,9,8),
    ):
        p=plan(durations)
        raw=encoded(p)
        files[name+"-plan.json"]=raw
        for policy in ("unique","path"):
            files[name+"-"+policy+".json"]=encoded(schedule(p,policy))
        files[name+"-optimal.json"]=encoded(generate(p))
        cases.append(dict(name=name,plan_sha256=hashlib.sha256(raw).hexdigest(),
                          unique=unique,path=path,optimum=optimal))
    files["schedule-demo-cases.json"]=encoded(cases)
    files["README.txt"]=b"""Schedule witness demo (Python 3.10+, standard library only).
Extract the ZIP, then run: python -I -S small_schedule_demo.py
Two invented five-task graphs, two identical workers, integer durations,
fixed dependencies, no preemption or external releases. The same graph
can reverse the winning priority policy when durations change.
Expected: path-wins unique=7/path=6/optimum=6;
unique-wins unique=8/path=9/optimum=8.
The producer generates a verified optimal simulated trace under the plan,
not a real worker execution. The demo checks existing-output refusal.
"""
    with ZipFile(output,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(files.items()):
            info=ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=9)


if __name__=="__main__":
    build(Path(sys.argv[1]))
