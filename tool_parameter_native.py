"""Purely local mock MCP schema and text-returning callback observations."""
import asyncio
import importlib.metadata
import json
from typing import Annotated
from types import FunctionType
from pydantic import Field
from tool_parameter_receipt import review


def fixture(name,mode):
    # Fixed fictional parameter names and text only. No caller-provided code.
    if mode=="alias": annotation=Annotated[str,Field(alias="wireName")]
    elif mode=="validation": annotation=Annotated[str,Field(validation_alias="wireName")]
    elif mode=="default": annotation=str
    else: annotation=str
    def schema_fn(schema): return schema
    def json_fn(json): return json
    def copy_fn(copy): return copy
    def value_fn(value): return value
    base={"schema":schema_fn,"json":json_fn,"copy":copy_fn,"value":value_fn}[name]
    result=FunctionType(base.__code__,base.__globals__,name+"_"+mode)
    result.__annotations__={name:annotation,"return":str}
    if mode=="default":
        result.__defaults__=(Field(alias="wireName"),)
    return result


async def replay():
    version=importlib.metadata.version("mcp")
    modern=version.startswith("2.")
    if modern:
        from mcp.server.mcpserver import MCPServer
        from mcp.client import Client
        server=MCPServer(name="literal-fixtures")
        handled_errors=()
    else:
        from mcp.server.fastmcp import FastMCP
        server=FastMCP("literal-fixtures")
        from mcp.server.fastmcp.exceptions import ToolError
        handled_errors=(ToolError,)
    plans={}
    for name in ("schema","json","copy","value"):
        for mode in ("alias","validation","default","plain"):
            fn=fixture(name,mode)
            fn=server.tool()(fn)
            plans[name+"_"+mode]=name if mode=="plain" else "wireName"

    async def collect(tools,call):
        schemas={t.name:getattr(t,"input_schema",None) or getattr(t,"inputSchema",None) for t in tools}
        results=[]
        for name,wire in plans.items():
            schema=schemas[name]
            rows=[]
            for ident,arg in (("declared",wire),("unknown","notDeclared")):
                try:
                    result=await call(name,{arg:"fictional-value"})
                    if getattr(result,"is_error",False):
                        rows.append({"id":ident,"status":"error","value":None})
                        continue
                    content=getattr(result,"content",None)
                    if content is None and isinstance(result,tuple):
                        content=result[0]
                    if content is None and isinstance(result,list):
                        content=result
                    value=content[0].text
                    rows.append({"id":ident,"status":"ok","value":value})
                except handled_errors:
                    rows.append({"id":ident,"status":"error","value":None})
            approved={"properties":[wire],"required":[wire],"probes":[
                {"id":"declared","status":"ok","value":"fictional-value"},
                {"id":"unknown","status":"error","value":None}]}
            actual={"properties":list(schema.get("properties",{})),"required":schema.get("required",[]),"probes":rows}
            results.append({"name":name,"approved":approved,"actual":actual,"receipt":review(approved,actual)})
        return results

    if modern:
        async with Client(server) as client:
            cases=await collect((await client.list_tools()).tools,client.call_tool)
    else:
        cases=await collect(await server.list_tools(),server.call_tool)
    return {"mcp":version,"pydantic":importlib.metadata.version("pydantic"),"cases":cases}


if __name__=="__main__":
    print(json.dumps(asyncio.run(replay()),sort_keys=True,indent=2))
