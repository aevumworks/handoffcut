"""Create deterministic standalone task-plan verification demo archive."""
from io import BytesIO
from pathlib import Path
import zipfile
FILES=("LICENSE","task_graph_store.py","task_priority_receipt.py","task_ready_plan.py",
       "task_ready_acceptance.py","task_ready_acceptance_native.py","task_ready_trial.py",
       "task-ready-acceptance-observed.json")
def build(root):
    out=BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
        for name in sorted(FILES):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED
            info.create_system=3;info.external_attr=0o100644<<16
            z.writestr(info,(root/name).read_bytes(),compress_type=zipfile.ZIP_STORED)
        info=zipfile.ZipInfo("README.txt",date_time=(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16
        z.writestr(info,b"Run python -S -B task_ready_trial.py with Python 3.10 or newer.\nFive native temporary SQLite plans and 28 intentionally altered controls.\nNo packages, API, network, dispatch or changes to source files.\n")
    return out.getvalue()
if __name__=="__main__":
    import sys
    sys.stdout.buffer.write(build(Path(__file__).parent))
