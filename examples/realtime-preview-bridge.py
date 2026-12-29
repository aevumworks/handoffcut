"""Actual Node prefix vs actual local Agents SDK receiver, only fictional text."""
import asyncio
import json
from pathlib import Path
import runpy
import subprocess
from importlib.metadata import version

ROOT=Path(__file__).resolve().parents[1]


async def main():
    script=r"""
      import {boundedTextPreview} from './bounded-text-preview.mjs';
      const text='A🐋B';
      const p=boundedTextPreview(text,{maxUtf16:2,maxUtf8:8});
      console.log(JSON.stringify({source:text,naive:text.slice(0,2),bounded:p.preview,truncated:p.truncated}));
    """
    fixture=json.loads(subprocess.check_output(["node","--input-type=module","-e",script],cwd=ROOT))
    replay=runpy.run_path(str(ROOT/"examples"/"realtime-tool-text-replay.py"))
    case=replay["case"]
    source,naive,bounded=fixture["source"],fixture["naive"],fixture["bounded"]
    result={}
    for name,value in (("full",source),("naive",naive),("bounded_preview",bounded)):
        r=await case(value)
        result[name]=r
    if not fixture["truncated"] or result["naive"]["received_count"]!=0 or result["full"]["received_count"]!=1 or result["bounded_preview"]["received_count"]!=1 or source==bounded:
        raise ValueError("unexpected bridge result")
    print(json.dumps({"sdk":version("openai-agents"),"cases":result,"explicit_preview_not_full":fixture["truncated"]},sort_keys=True))


if __name__=="__main__":
    asyncio.run(main())
