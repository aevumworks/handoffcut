"""Actual local ADK in-memory and on-disk artifact storage comparison."""
import asyncio
from importlib.metadata import version
import json
from pathlib import Path
import tempfile
from portable_artifact_guard import payload,save_verified

async def replay():
    from google.genai import types
    from google.adk.artifacts import InMemoryArtifactService,FileArtifactService
    cases={
        "text":types.Part(text="invented 中文"),
        "empty-text":types.Part(text=""),
        "inline":types.Part(inline_data=types.Blob(mime_type="application/octet-stream",data=b"\0\xff\1")),
        "empty-inline":types.Part(inline_data=types.Blob(mime_type="application/octet-stream",data=b"")),
        "named-inline":types.Part(inline_data=types.Blob(mime_type="application/octet-stream",data=b"x",display_name="示例.bin")),
        "missing-inline":types.Part(inline_data=types.Blob(mime_type="image/png")),
        "missing-uri":types.Part(file_data=types.FileData(mime_type="image/png")),
        "empty-uri":types.Part(file_data=types.FileData(mime_type="image/png",file_uri="")),
        "missing-mime":types.Part(inline_data=types.Blob(data=b"abc")),
        "empty-part":types.Part(),
        "ambiguous":types.Part(text="text",inline_data=types.Blob(mime_type="application/octet-stream",data=b"byte"))
    }
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        for backend,service in (("memory",InMemoryArtifactService()),("file",FileArtifactService(Path(tmp)/"store"))):
            for name,part in cases.items():
                before=part.model_dump(mode="python",exclude_none=True)
                kwargs={"app_name":"demo","user_id":"local","session_id":"session","filename":name+".bin"}
                try:
                    v=await service.save_artifact(artifact=part,**kwargs)
                    native="success"
                except Exception as exc:
                    native=type(exc).__name__
                    v=None
                native_receipt=None
                readback="not-saved"
                if v is not None:
                    try:
                        loaded=await service.load_artifact(version=v,**kwargs)
                        readback="missing" if loaded is None else "returned"
                        if loaded is not None:
                            try:
                                native_receipt=payload(loaded.model_dump(mode="python",exclude_none=True))
                            except ValueError:
                                readback="returned-outside-portable-profile"
                    except Exception as exc:
                        readback=type(exc).__name__
                roster=await service.list_versions(**kwargs)
                guarded={**kwargs,"filename":"guard-"+name+".bin"}
                try:
                    expected=payload(before)
                except ValueError:
                    expected=None
                try:
                    result=await save_verified(service,artifact=part,**guarded)
                    checked=result["payload"]
                except ValueError:
                    checked=None
                guarded_versions=await service.list_versions(**guarded)
                assert checked==expected,(backend,name,checked,expected)
                assert guarded_versions==([0] if expected is not None else [])
                assert part.model_dump(mode="python",exclude_none=True)==before
                rows.append({"backend":backend,"case":name,"native":native,"native_readback":readback,"native_versions":roster,"native_payload":native_receipt,"guarded_versions":guarded_versions,"guarded_payload":checked})
    return {"adk":version("google-adk"),"cases":len(rows),"rows":rows}
if __name__=="__main__":
    print(json.dumps(asyncio.run(replay()),sort_keys=True,indent=2))
