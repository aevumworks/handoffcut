"""Native, disposable Python child stdout/line framing observation."""
import asyncio,json,sys,time,subprocess,tempfile,hashlib
from pathlib import Path
from stdout_stage_receipt import assess,review_trace

CHILD=r'''
import sys
sys.stdout.reconfigure(newline="\n")
sys.stderr.reconfigure(newline="\n")
mode=sys.argv[1]
if mode=="line":print("BEGIN",flush=True)
elif mode=="buffered":print("BEGIN",flush=False)
elif mode=="partial":print("BEGIN",end="",flush=True)
elif mode=="stderr":print("PROGRESS",file=sys.stderr,flush=True)
print("READY:"+str(mode!="stderr"),file=sys.stderr,flush=True)
sys.stdin.buffer.read(1)
if mode=="partial":print("",flush=True)
if mode=="stderr":print("BEGIN",flush=True)
print("END",flush=True)
'''
EXPECTED=b"BEGIN\nEND\n"

async def observe(mode):
    process=await asyncio.create_subprocess_exec(sys.executable,"-I","-B","-c",CHILD,mode,
      stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
    data=bytearray();marks={};events=[];ready=asyncio.Event();progress=False;attempt=False;eof=False
    async def read_stdout():
        nonlocal eof
        while True:
            chunk=await process.stdout.read(4096)
            if not chunk:eof=True;events.append({"kind":"stdout_eof"});return
            if len(data)+len(chunk)>1024*1024:raise ValueError("fixture output exceeds bound")
            marks.setdefault("raw",time.monotonic_ns());data.extend(chunk);events.append({"kind":"stdout","data_hex":chunk.hex()})
            if b"\n" in data:marks.setdefault("line",time.monotonic_ns())
    async def read_stderr():
        nonlocal progress,attempt
        while True:
            line=await process.stderr.readline()
            if not line:return
            if line==b"PROGRESS\n":progress=True;events.append({"kind":"stderr_progress"})
            elif line.startswith(b"READY:"):
                attempt=line==b"READY:True\n"
                if attempt:events.append({"kind":"attempt"})
                ready.set()
    async def wait_exit():
        code=await process.wait();events.append({"kind":"exit","code":code})
    readers=[asyncio.create_task(read_stdout()),asyncio.create_task(read_stderr()),asyncio.create_task(wait_exit())]
    try:
        await asyncio.wait_for(ready.wait(),3)
        # Same finite observation window for every mode. No speed claim.
        await asyncio.sleep(0.20)
        raw_before="raw" in marks;line_before="line" in marks;progress_before=progress
        checkpoint=time.monotonic_ns();events.append({"kind":"checkpoint"})
        process.stdin.write(b"x");await process.stdin.drain();process.stdin.close()
        await asyncio.wait_for(asyncio.gather(*readers),3)
        r=assess(attempt_declared=attempt,raw_before=raw_before,line_before=line_before,
                 stderr_before=progress_before,delivered=bytes(data),expected=EXPECTED,eof=eof,exit_code=process.returncode)
        assert review_trace(events,EXPECTED)==r
        with tempfile.TemporaryDirectory(prefix="stdout-stage-") as td:
            root=Path(td); trace=root/"trace.json";expected=root/"expected.bin"
            trace.write_text(json.dumps(events));expected.write_bytes(EXPECTED)
            cli=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("stdout_stage_receipt.py")),str(trace),str(expected),"--require-expected-sha256",hashlib.sha256(EXPECTED).hexdigest()],capture_output=True,timeout=5)
            assert cli.returncode==0 and json.loads(cli.stdout)==r
        return {"mode":mode,"receipt":r,"raw_before_from_clock":marks["raw"]<checkpoint,
                "line_before_from_clock":marks["line"]<checkpoint}
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
        for t in readers:
            if not t.done():t.cancel()
        await asyncio.gather(*readers,return_exceptions=True)

async def main():
    rows=[]
    stages={"line":"complete_line_before_checkpoint","buffered":"declared_attempt_without_observed_stdout","partial":"partial_stdout_before_checkpoint","stderr":"stderr_only_before_checkpoint"}
    for _ in range(3):
        for mode in stages:
            row=await observe(mode)
            assert row["receipt"]["stage"]==stages[mode],row
            assert row["receipt"]["delivery_matches"]
            assert row["raw_before_from_clock"]==row["receipt"]["raw_before_checkpoint"]
            assert row["line_before_from_clock"]==row["receipt"]["line_before_checkpoint"]
            rows.append(row)
    print(json.dumps({"cases":rows,"count":len(rows),"python_major_minor":f"{sys.version_info.major}.{sys.version_info.minor}"},sort_keys=True,indent=2))
if __name__=="__main__":asyncio.run(main())
