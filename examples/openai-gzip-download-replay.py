"""Actual SDK/httpx2 clean-iterator gzip replay with pinned open-file methods from #4558."""
import argparse
import __future__
import stat
import sys
import ast
import asyncio
import gzip
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx2
import openai
import openai._response as response_module
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gzip_delivery_receipt import review as raw_review

PIN="75b3ea71ae2a129865ac83cd951646420618ee5ba791d876e1c6df702f6d811b"


def patch_methods(p):
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=PIN:raise ValueError("source pin")
    root=ast.parse(data)
    scope=response_module.__dict__
    scope['stat']=stat
    for name in ("_open_download","_start_download"):
        node=next(n for n in root.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(p),"exec",flags=__future__.annotations.compiler_flag),scope)
    for name in ("StreamedBinaryAPIResponse","AsyncStreamedBinaryAPIResponse"):
        cls=next(n for n in root.body if isinstance(n,ast.ClassDef) and n.name==name)
        node=next(n for n in cls.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name=="stream_to_file")
        local={}
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(p),"exec",flags=__future__.annotations.compiler_flag),scope,local)
        setattr(getattr(response_module,name),"stream_to_file",local["stream_to_file"])


def fixture():
    full=gzip.compress(b"abc",mtime=0)
    return {"intact":(full,b"abc"),"empty":(gzip.compress(b"",mtime=0),b""),
            "header_only":(full[:10],b"abc"),"missing_trailer":(full[:-1],b"abc")}


def parts(body):
    # The transport ends normally. No ReadError and no false Content-Length.
    yield body[:10]
    if body[10:]:yield body[10:]


def headers(body,declared):
    h={"Content-Encoding":"gzip","Content-Type":"application/octet-stream"}
    if declared:h["Content-Length"]=str(len(body))
    return h


def sync(body,dest,chunk,declared):
    transport=httpx2.MockTransport(lambda _:httpx2.Response(200,headers=headers(body,declared),content=parts(body)))
    try:
        with openai.OpenAI(api_key="synthetic",http_client=httpx2.Client(transport=transport)) as client:
            with client.files.with_streaming_response.content("file-test") as response:
                response.stream_to_file(dest,chunk_size=chunk)
    except httpx2.DecodingError as e:
        return type(e).__name__
    return None


async def async_run(body,dest,chunk,declared):
    async def stream():
        for b in parts(body):yield b
    transport=httpx2.MockTransport(lambda _:httpx2.Response(200,headers=headers(body,declared),content=stream()))
    try:
        async with openai.AsyncOpenAI(api_key="synthetic",http_client=httpx2.AsyncClient(transport=transport)) as client:
            async with client.files.with_streaming_response.content("file-test") as response:
                await response.stream_to_file(dest,chunk_size=chunk)
    except httpx2.DecodingError as e:
        return type(e).__name__
    return None


def replay(source):
    patch_methods(source)
    out=[]
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)/"result"
        stage=Path(tmp)/"stage"
        for name,(body,approved) in fixture().items():
            raw_receipt=raw_review(parts(body),hashlib.sha256(approved).hexdigest(),len(approved))
            assert raw_receipt["matched"]==(name in ("intact","empty"))
            for chunk in (2,8):
                for declared in (False,True):
                    for mode in ("sync","async"):
                        def transfer(p):
                            return sync(body,p,chunk,declared) if mode=="sync" else asyncio.run(async_run(body,p,chunk,declared))
                        dest.write_bytes(b"previous")
                        error=transfer(dest)
                        direct=dest.read_bytes()
                        dest.write_bytes(b"previous");stage.write_bytes(b"")
                        staged_error=transfer(stage)
                        candidate=stage.read_bytes()
                        assert staged_error==error
                        published=staged_error is None and hashlib.sha256(candidate).digest()==hashlib.sha256(approved).digest()
                        if published:os.replace(stage,dest)
                        else:stage.unlink()
                        final=dest.read_bytes()
                        assert final==(approved if published else b"previous")
                        out.append({"case":name,"chunk_size":chunk,"content_length":declared,"mode":mode,
                                    "error":error,"direct":direct.decode("ascii"),"staged":candidate.decode("ascii"),
                                    "published":published,"final":final.decode("ascii"),
                                    "raw_receipt_matched":raw_receipt["matched"],"raw_receipt_reason":raw_receipt["reason"]})
    assert len(out)==32
    strict=httpx2.__version__=="2.18.2"
    assert httpx2.__version__ in ("2.18.1","2.18.2")
    for c in out:
        case=c["case"]
        if case in ("intact","empty"):assert c["published"] and c["error"] is None
        elif case=="header_only":
            assert not c["published"] and c["direct"]==("previous" if strict else "")
            assert c["error"]==("DecodingError" if strict else None)
        else:
            assert c["published"]==(not strict)
            assert c["direct"]==(("ab" if c["chunk_size"]==2 else "previous") if strict else "abc")
            assert c["error"]==("DecodingError" if strict else None)
    return {"sdk":openai.__version__,"httpx2":httpx2.__version__,"source_sha256":PIN,
            "model_called":False,"mock_transport_clean_iterator":True,"cases":out}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path)
    print(json.dumps(replay(p.parse_args().source),sort_keys=True,indent=2))
