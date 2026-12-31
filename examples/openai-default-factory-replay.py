"""Actual installed OpenAI beta tools, local synthetic arguments only."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from default_factory_receipt import review

def replay():
    import openai,pydantic
    from openai.lib.beta.agents import function_tool,pydantic_function_tool
    from pydantic import BaseModel,ConfigDict,Field,ValidationError
    from itertools import product
    calls=[]
    class Strict(BaseModel):
        model_config=ConfigDict(extra="forbid")
    def strict_factory(data): return data["title"]
    def fallback_factory(data): return data.get("title","UNTITLED")
    def constant_factory(): return "DEFAULT"
    def chained_factory(data): return data["display_title"]+"!"
    class StrictTitle(Strict):
        title:str
        display_title:str=Field(default_factory=strict_factory)
    class FallbackTitle(Strict):
        title:str
        display_title:str=Field(default_factory=fallback_factory)
    class ConstantTitle(Strict):
        title:str
        display_title:str=Field(default_factory=constant_factory)
    class ChainTitle(Strict):
        title:str
        display_title:str=Field(default_factory=fallback_factory)
        caption:str=Field(default_factory=chained_factory)
    def emit(value):
        calls.append(value)
        return value
    @function_tool
    def strict(title:str,display_title:str=Field(default_factory=strict_factory))->str:
        return emit(display_title)
    @function_tool
    def fallback(title:str,display_title:str=Field(default_factory=fallback_factory))->str:
        return emit(display_title)
    @function_tool
    def constant(title:str,display_title:str=Field(default_factory=constant_factory))->str:
        return emit(display_title)
    @function_tool
    def chain(title:str,display_title:str=Field(default_factory=fallback_factory),caption:str=Field(default_factory=chained_factory))->str:
        return emit(caption)
    families={
        "strict":(strict,pydantic_function_tool(StrictTitle,handler=lambda m:emit(m.display_title))),
        "fallback":(fallback,pydantic_function_tool(FallbackTitle,handler=lambda m:emit(m.display_title))),
        "constant":(constant,pydantic_function_tool(ConstantTitle,handler=lambda m:emit(m.display_title))),
        "chain":(chain,pydantic_function_tool(ChainTitle,handler=lambda m:emit(m.caption))),
    }
    def execute(tool,args):
        schema=tool.definition["parameters"]
        calls.clear()
        out=None
        try:
            out=tool(dict(args))
            status="returned"
        except ValidationError:
            status="validation-error"
        except KeyError:
            status="factory-error"
        return {"properties":list(schema["properties"]),"required":schema.get("required",[]),
                "status":status,"output":out,"handler_calls":len(calls)}
    result={}
    details=[]
    for family,(decorated,explicit) in families.items():
        counts={"scenarios":0,"decorated_exact":0,"explicit_exact":0,"decorated_silent_wrong":0,"decorated_factory_errors":0,"both_reject_invalid":0}
        names=["title","display_title"]+(["caption"] if family=="chain" else [])
        for title,display,caption in product(["夜雨","book",""],[None,"OVERRIDE"],[None,"CAPTION"] if family=="chain" else [None]):
            args={"title":title}
            if display is not None: args["display_title"]=display
            if caption is not None: args["caption"]=caption
            intended=display if display is not None else ("DEFAULT" if family=="constant" else title)
            if family=="chain": intended=caption if caption is not None else intended+"!"
            expected={"properties":names,"required":["title"],"status":"returned","output":intended,"handler_calls":1}
            d,e=execute(decorated,args),execute(explicit,args)
            for route,obs in (("decorated",d),("explicit",e)):
                counts[route+"_exact"]+=review(expected,obs)["accepted"]
            counts["scenarios"]+=1
            counts["decorated_silent_wrong"]+=d["status"]=="returned" and d["output"]!=intended
            counts["decorated_factory_errors"]+=d["status"]=="factory-error"
            if d!=expected:
                details.append({"family":family,"arguments":args,"expected":expected,"decorated":d,"explicit":e})
        # Omit a required field with all defaults explicitly supplied, so the
        # intended failure is validation, not the default factory itself.
        args={"display_title":"OVERRIDE"}
        if family=="chain": args["caption"]="CAPTION"
        expected={"properties":names,"required":["title"],"status":"validation-error","output":None,"handler_calls":0}
        d,e=execute(decorated,args),execute(explicit,args)
        counts["both_reject_invalid"]+=review(expected,d)["accepted"] and review(expected,e)["accepted"]
        result[family]=counts
    return {"openai":openai.__version__,"pydantic":pydantic.__version__,"families":result,"differences":details}
if __name__=="__main__": print(json.dumps(replay(),ensure_ascii=True,sort_keys=True))
