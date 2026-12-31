"""Run pinned upstream speech example with an entirely local mock event stream."""
import argparse
import asyncio
import base64
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import ModuleType,SimpleNamespace as NS
from unittest.mock import patch
import wave
from speech_publication_receipt import review,sha

PIN="bdde61c602a4f23fe8a3049da53f8a98f5d8bf6a4ab54e919091d423e818047a"
def pcm(data):return NS(type="response.output_audio.delta",delta=base64.b64encode(data).decode())
def done(status):return NS(type="response.done",response=NS(status=status))
class Context:
    def __init__(self,value):self.value=value
    async def __aenter__(self):return self.value
    async def __aexit__(self,*args):return False
async def noop(**kwargs):pass
class Connection:
    session=NS(update=noop);conversation=NS(item=NS(create=noop));response=NS(create=noop)
    def __init__(self,events):self.events=events
    async def __aiter__(self):
        for event in self.events:yield event
def fake_openai(events):
    return lambda:Context(NS(realtime=NS(connect=lambda **kwargs:Context(Connection(events)))))
def prior():
    b=io.BytesIO()
    with wave.open(b,"wb") as w:w.setparams((1,2,24000,0,"NONE","not compressed"));w.writeframes(bytes(range(20)))
    return b.getvalue()
def replay(source):
    if hashlib.sha256(source.read_bytes()).hexdigest()!=PIN:raise ValueError("source pin")
    examples=[("completed",[pcm(b"\x10\x00\x20\x00"),done("completed")]),
              ("cancelled",[pcm(b"\x10\x00"),done("cancelled")]),
              ("failed",[pcm(b"\x10\x00"),done("failed")]),
              ("incomplete",[pcm(b"\x10\x00"),done("incomplete")]),
              ("eof",[pcm(b"\x10\x00")]),("no-audio",[done("completed")]),
              ("error",[pcm(b"\x10\x00"),NS(type="error")]),
              ("bad-base64",[NS(type="response.output_audio.delta",delta="!")])]
    module=ModuleType("openai");rows=[]
    for name,events in examples:
        module.AsyncOpenAI=fake_openai(events)
        with patch.dict(sys.modules,{"openai":module}):
            speak=runpy.run_path(str(source))["speak"]
        with tempfile.TemporaryDirectory() as td:
            target=Path(td)/"approved.wav";original=prior();target.write_bytes(original)
            result="success"
            try:
                with redirect_stdout(io.StringIO()):asyncio.run(speak("local fixture",target))
            except Exception as exc:result=type(exc).__name__
            got=target.read_bytes()
            with wave.open(io.BytesIO(got),"rb") as w:frames=w.getnframes()
            terminal=name if name in ("completed","cancelled","failed","incomplete","eof") else "error"
            plan={"status":terminal,"previous_sha256":sha(original),"pcm_sha256":sha(b"\x10\x00\x20\x00") if terminal=="completed" else None,"frames":2 if terminal=="completed" else None}
            receipt=review(plan,got)
            if terminal!="completed" and not review(plan,original)["match"]:raise AssertionError("original control")
            rows.append({"receipt":receipt,"scenario":name,"result":result,"previous_preserved":got==original,"frames":frames,"approved_sha256":hashlib.sha256(original).hexdigest(),"received_sha256":hashlib.sha256(got).hexdigest()})
    return {"source_sha256":PIN,"mocked_openai":True,"cases":rows}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);a=p.parse_args()
    print(json.dumps(replay(a.source),sort_keys=True,separators=(",",":")))
