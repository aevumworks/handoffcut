"""Bind a restricted trusted synchronous callback using real Pydantic field names."""
import inspect
import re

def bind_named_tool(callback,*,name=None,description=None):
    """Local beta Agents tool adapter for scalar named parameters.

    Trusted Python functions only; factories run in-process as usual.
    No runtime client, network, alias translation or tool invocation here.
    """
    from pydantic import BaseModel,ConfigDict,create_model
    from pydantic.fields import FieldInfo
    from openai.lib.beta.agents import pydantic_function_tool
    if not inspect.isfunction(callback) or inspect.iscoroutinefunction(callback):
        raise ValueError("synchronous Python function required")
    sig=inspect.signature(callback)
    if not 1<=len(sig.parameters)<=64:raise ValueError("bounded named fields")
    tool_name=callback.__name__ if name is None else name
    if type(tool_name) is not str or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}",tool_name):raise ValueError("explicit tool name")
    fields={}
    for key,p in sig.parameters.items():
        if (p.kind not in (p.POSITIONAL_OR_KEYWORD,p.KEYWORD_ONLY) or key.startswith("_")
            or hasattr(BaseModel,key) or p.annotation not in (str,int,float,bool)):
            raise ValueError("unsupported parameter: "+key)
        default=... if p.default is p.empty else p.default
        if isinstance(default,FieldInfo) and any(getattr(default,k,None) is not None for k in ("alias","validation_alias","serialization_alias")):
            raise ValueError("aliases outside named profile")
        if not isinstance(default,FieldInfo) and default is not ... and type(default) not in (str,int,float,bool):
            raise ValueError("unsupported scalar default")
        fields[key]=(p.annotation,default)
    model=create_model(tool_name+"Arguments",__config__=ConfigDict(extra="forbid",validate_default=True),**fields)
    def handler(value):
        return callback(**{key:getattr(value,key) for key in fields})
    tool=pydantic_function_tool(model,handler=handler,name=tool_name,description=description or inspect.getdoc(callback) or "")
    schema=tool.definition["parameters"]
    if list(schema["properties"])!=list(fields):raise ValueError("declared field order/name changed")
    return tool
