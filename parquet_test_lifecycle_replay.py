"""Real pytester fixture lifecycle vs a normal or isolated Parquet round-trip."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
import pandas as pd
import pyarrow as pa
import pytest

BASE='''import io
import pandas as pd

def roundtrip(tmp_path, ordinal):
    source=pd.DataFrame({"period":pd.period_range("2020-01",periods=3,freq="M"),"value":[ordinal,2,3]})
    file=tmp_path/"local.parquet"
    source.to_parquet(file,index=False)
    pd.testing.assert_frame_equal(pd.read_parquet(file),source)
'''
def run_one(root,name,fixture,prewarm,selected):
    base=root/name;base.mkdir()
    file=base/"test_roundtrip.py";report=base/"report.xml"
    code=BASE
    if fixture:code+='\npytest_plugins=["pytester"]\n'
    if prewarm:code+='\npd.DataFrame().to_parquet(io.BytesIO())\n'
    for i in (1,2):
        code+=f"\ndef test_case_{i}({('pytester, ' if fixture else '')}tmp_path):\n    roundtrip(tmp_path,{i})\n"
    file.write_text(code,encoding="utf8")
    cmd=[sys.executable,"-m","pytest","-q","--junitxml",str(report),str(file)+("::test_case_"+str(selected) if selected else "")]
    env=dict(os.environ,PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    p=subprocess.run(cmd,cwd=base,env=env,capture_output=True,text=True,timeout=40)
    if not report.is_file():raise RuntimeError("test report unavailable: "+p.stderr[-600:])
    xml=ET.parse(report).getroot()
    cases=[]
    for case in xml.iter("testcase"):
        bad=case.find("failure")
        err=case.find("error")
        skip=case.find("skipped")
        if bad is not None or err is not None:
            event=bad if bad is not None else err
            detail=(event.get("message","")+" "+(event.text or ""))
            status="duplicate_extension" if "already defined" in detail and "pandas.period" in detail else "other_failure"
        elif skip is not None:status="skipped"
        else:status="passed"
        cases.append({"test":case.get("name"),"status":status})
    return dict(mode=name,exit=p.returncode,cases=cases)

def run():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        rows=[run_one(root,"ordinary_pair",False,False,None),
              run_one(root,"pytester_pair",True,False,None),
              run_one(root,"pytester_isolated_1",True,False,1),
              run_one(root,"pytester_isolated_2",True,False,2),
              run_one(root,"pytester_prewarmed_pair",True,True,None)]
    return dict(pandas=pd.__version__,pyarrow=pa.__version__,pytest=pytest.__version__,rows=rows)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
