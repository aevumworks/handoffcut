"""Actual isolated xarray reads using invented local backend entry points."""
import importlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from xarray_backend_selection import review

PLUGIN='''from pathlib import Path
import xarray as xr
from xarray.backends import BackendEntrypoint
class Backend(BackendEntrypoint):
    description="Invented text backend"
    def open_dataset(self, filename_or_obj, *, drop_variables=None):
        n=int(Path(filename_or_obj).read_text())
        result=xr.Dataset({"value":("row",[n,n+1])},coords={"row":[0,1]})
        return result.drop_vars(drop_variables) if drop_variables else result
'''

def child(root,count,selected,mode):
    # Metadata-only inventory does not load any backend.
    if importlib.metadata.entry_points(group="xarray.backends"):
        raise RuntimeError("use a clean environment without third-party xarray backends")
    import xarray as xr
    sys.path.insert(0,str(root))
    name=f"fixture{selected}"
    checked=review(name,name,f"{name}:Backend")
    assert checked["matched"]
    assert not any(f"fixture{i}" in sys.modules for i in range(count))
    if mode=="class":
        # This class is known application-owned fixture code, not a dynamic
        # import of an arbitrary user-provided entry point.
        cls=importlib.import_module(name).Backend
        engine=cls
    else:
        engine=name
    with xr.open_dataset(root/"source.txt",engine=engine) as data:
        values=data["value"].values.tolist()
        rows=data["row"].values.tolist()
    loaded=[f"fixture{i}" for i in range(count) if f"fixture{i}" in sys.modules]
    assert values==[17,18] and rows==[0,1]
    assert name in loaded
    if mode=="class":assert loaded==[name]
    return {"version":xr.__version__,"mode":mode,"count":count,"selected":name,
            "loaded":loaded,"values":values,"rows":rows}

def run(count,selected,mode):
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        (root/"source.txt").write_text("17")
        for i in range(count):
            name=f"fixture{i}"
            (root/(name+".py")).write_text(PLUGIN)
            info=root/(name+"-1.0.dist-info");info.mkdir()
            (info/"METADATA").write_text(f"Metadata-Version: 2.3\nName: {name}\nVersion: 1.0\n")
            (info/"entry_points.txt").write_text(f"[xarray.backends]\n{name} = {name}:Backend\n")
        r=subprocess.run([sys.executable,"-B",__file__,"child",str(root),str(count),str(selected),mode],
                         capture_output=True,text=True,timeout=30)
        if r.returncode:raise RuntimeError(r.stderr)
        return json.loads(r.stdout)

if __name__=="__main__":
    if len(sys.argv)>1:
        print(json.dumps(child(Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5]),sort_keys=True))
    else:
        results=[run(count,count//2,mode) for count in (1,4,8) for mode in ("name","class")]
        print(json.dumps(results,sort_keys=True,indent=2))
