"""Compare portable inline/text artifact payloads without fetching references."""
import hashlib

LIMIT=16*1024*1024

def payload(part):
    # Accept a model_dump(mode="python", exclude_none=True) mapping.
    # This deliberately restricted common storage profile is opt-in.
    if not isinstance(part,dict) or len(part)!=1:
        raise ValueError("exactly one supported payload field required")
    if "text" in part:
        text=part["text"]
        if type(text) is not str:
            raise ValueError("explicit text string required")
        data=text.encode("utf-8")
        kind="text"
        mime=None
        display=None
    elif "inline_data" in part:
        blob=part["inline_data"]
        if not isinstance(blob,dict) or not {"data","mime_type"}<=set(blob) or set(blob)-{"data","mime_type","display_name"}:
            raise ValueError("explicit inline bytes and MIME required")
        data=blob["data"]
        mime=blob["mime_type"]
        display=blob.get("display_name")
        if type(data) is not bytes or not data or type(mime) is not str or not mime.strip():
            raise ValueError("explicit nonempty byte payload and MIME required")
        if display is not None and type(display) is not str:
            raise ValueError("display name must be text")
        kind="inline"
    else:
        raise ValueError("only self-contained text or inline bytes are supported")
    if len(data)>LIMIT:
        raise ValueError("payload byte budget")
    return {"kind":kind,"length":len(data),"sha256":hashlib.sha256(data).hexdigest(),"mime":mime,"display_name":display}

def receipt(expected,actual):
    """The two selected payloads must preserve type, bytes and declarations."""
    a,b=payload(expected),payload(actual)
    return {"matched":a==b,"expected":a,"actual":b}

async def save_verified(service,*,artifact,app_name,user_id,session_id,filename):
    """Opt-in preflight and readback; does not roll back a failed publication."""
    before=artifact.model_dump(mode="python",exclude_none=True)
    expected=payload(before)
    kwargs={"app_name":app_name,"user_id":user_id,"session_id":session_id,"filename":filename}
    version=await service.save_artifact(artifact=artifact,**kwargs)
    loaded=await service.load_artifact(version=version,**kwargs)
    if loaded is None or payload(loaded.model_dump(mode="python",exclude_none=True))!=expected:
        raise ValueError("published artifact did not match approved payload")
    return {"version":version,"payload":expected}
