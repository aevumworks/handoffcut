"""Actual installed OpenAI SDK adapter with data-aware fields; no network."""
import json
import openai,pydantic
from pydantic import Field,ValidationError
from named_tool_binding import bind_named_tool

def run():
    called=[]
    def label(title:str, display:str=Field(default_factory=lambda data:data["title"]), *,
              caption:str=Field(default_factory=lambda data:data["display"]+"!"), count:int=2):
        called.append(1);return caption*count
    tool=bind_named_tool(label)
    rows=[]
    for title in ("", "夜雨","Hello"):
        for display in (None,"","override"):
            for caption in (None,"explicit"):
                for count in (None,0,3):
                    args={"title":title}
                    if display is not None:args["display"]=display
                    if caption is not None:args["caption"]=caption
                    if count is not None:args["count"]=count
                    want=(caption if caption is not None else (display if display is not None else title)+"!")*(2 if count is None else count)
                    called.clear();got=tool(args)
                    rows.append([args,want,got,len(called)])
                    assert got==want and len(called)==1
    rejected=[]
    for args in ({},{"title":"x","other":"x"},{"title":[]},{"title":"x","count":"NaN"}):
        called.clear()
        try:tool(args)
        except ValidationError:rejected.append([args,len(called)])
        else:raise AssertionError("invalid accepted")
        assert not called
    def alias(x:str=Field(alias="other")):return x
    def positional(x:str,/):return x
    def variadic(*x:str):return x
    async def coroutine(x:str):return x
    def untyped(x):return x
    unsupported=[]
    for callback in (alias,positional,variadic,coroutine,untyped):
        try:bind_named_tool(callback)
        except ValueError:unsupported.append(callback.__name__)
        else:raise AssertionError("unsupported callback bound")
    return {"unsupported":unsupported,"openai":openai.__version__,"pydantic":pydantic.__version__,"schema_fields":list(tool.definition["parameters"]["properties"]),"required":tool.definition["parameters"]["required"],"rows":rows,"rejected":rejected}

if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
