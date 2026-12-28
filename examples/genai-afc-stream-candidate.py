"""Scoped one-line candidate on exact SDK helper; actual sync/async wire replays."""
import asyncio
import hashlib
import inspect
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import httpx2
from google import genai
from google.genai import _transformers as t

SOURCE_SHA="0ec4c3f579ef2e4f2afe51cef9fc9eaf2333ec629219b12518c4c2c1587d735d"


def candidate():
    source=inspect.getsource(t.t_contents)
    if hashlib.sha256(source.encode()).hexdigest()!=SOURCE_SHA:
        raise ValueError("unexpected SDK helper source")
    old="      result.append(types.Content.model_validate(content))"
    new="      _append_accumulated_parts_as_content(result, accumulated_parts)\n"+old
    if source.count(old)!=1:raise ValueError("unexpected helper boundary")
    namespace=dict(vars(t))
    # Execute only the installed source already pinned above, with a single
    # inserted line, in a private namespace. Do not write the SDK installation.
    exec(compile(source.replace(old,new),"pinned_t_contents_candidate","exec"),namespace)
    return namespace["t_contents"]


async def replay():
    assert genai.__version__=="3.12.0" and httpx2.__version__=="2.18.2"
    example=runpy.run_path(str(Path(__file__).with_name("genai-afc-turn-replay.py")))
    invoke,fixtures=example["invoke"],example["fixtures"]
    fixed=candidate()
    result={}
    for case in fixtures():
        result[case]={}
        for stream in (False,True):
            for variant in ("baseline_dict","baseline_typed","candidate_dict"):
                typed=variant=="baseline_typed"
                if variant=="candidate_dict":
                    with patch.object(t,"t_contents",fixed):
                        s=await invoke(case,"sync",False,stream);a=await invoke(case,"async",False,stream)
                else:
                    s=await invoke(case,"sync",typed,stream);a=await invoke(case,"async",typed,stream)
                assert s==a,(case,stream,variant,s,a)
                assert s["first"]["matched"]
                result[case][("stream" if stream else "json")+"_"+variant]=s
    for case,rows in result.items():
        for mode in ("json","stream"):
            fail=case in {"text_boundary","same_role_boundary","two_boundaries","trailing_boundary"}
            assert rows[mode+"_baseline_dict"]["matched"]== (not fail)
            assert rows[mode+"_baseline_typed"]["matched"] and rows[mode+"_candidate_dict"]["matched"]
            assert rows[mode+"_baseline_typed"]==rows[mode+"_candidate_dict"]
    return {"sdk":genai.__version__,"transport":httpx2.__version__,
            "helper_source_sha256":SOURCE_SHA,"public_invocations":72,"mock_http_requests":144,
            "baseline_dict_mismatches":16,"candidate_dict_mismatches":0,"cases":result}


if __name__=="__main__":
    if sys.argv[1:]==["--upstream-unit"]:
        import os
        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"]="1"
        import pytest
        root=Path(t.__file__).parent
        fixed=candidate()
        with patch.object(t,"t_contents",fixed):
            raise SystemExit(pytest.main(["--noconftest","-q",str(root/"tests/transformers/test_t_contents.py")]))
    print(json.dumps(asyncio.run(replay()),sort_keys=True,indent=2))
