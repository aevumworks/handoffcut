"""Restricted adapter for caller-owned, explicit Gemini message configs.

Returns a detached configuration and a narrow preflight receipt. Does not
send a request or authorize invocation. Do not mutate the returned snapshot.
"""
from types import FunctionType
from chat_stream_preflight import review

def prepare(config):
    from google.genai import types
    if type(config) is not types.GenerateContentConfig:
        raise ValueError("explicit SDK message config required")
    # Restrict to ordinary Python functions, not arbitrary deep-copy hooks,
    # bound methods, MCP sessions, mixed tool objects, or declarations.
    if type(config.tools) is not list or not config.tools or any(type(t) is not FunctionType for t in config.tools):
        raise ValueError("ordinary local Python function roster required")
    if set(config.model_fields_set)-{"tools","tool_config","automatic_function_calling"}:
        raise ValueError("unreviewed configuration fields")
    if type(config.tool_config) is not types.ToolConfig or type(config.tool_config.function_calling_config) is not types.FunctionCallingConfig:
        raise ValueError("explicit function configuration required")
    if set(config.tool_config.model_fields_set)-{"function_calling_config"}:
        raise ValueError("unreviewed tool configuration")
    if set(config.tool_config.function_calling_config.model_fields_set)-{"stream_function_call_arguments"}:
        raise ValueError("unreviewed function configuration")
    afc=config.automatic_function_calling
    if afc is not None and (type(afc) is not types.AutomaticFunctionCallingConfig or
        set(afc.model_fields_set)-{"disable","maximum_remote_calls"}):
        raise ValueError("unreviewed automatic configuration")
    snap=config.model_copy(deep=True)
    flag=snap.tool_config.function_calling_config.stream_function_call_arguments
    if type(flag) is not bool:raise ValueError("explicit streaming bool required")
    flags=snap.automatic_function_calling
    disabled=flags.disable if flags is not None and flags.disable is not None else False
    limit=flags.maximum_remote_calls if flags is not None else None
    projection={"streamed_arguments":flag,"afc_disabled":disabled,"max_remote_calls":limit,"local_callable_tools":True}
    result=review(projection)
    if not result["matched"]:raise ValueError("streamed arguments with local AFC")
    if len(snap.tools)!=len(config.tools) or any(a is not b for a,b in zip(snap.tools,config.tools)):
        raise ValueError("tool roster identity changed")
    return snap,result
