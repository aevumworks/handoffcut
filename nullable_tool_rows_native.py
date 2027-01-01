"""Local in-process MCP fixtures only; no network or model calls."""
import asyncio,importlib.metadata,json
from nullable_tool_rows import review

async def study():
    version=importlib.metadata.version('mcp');modern=version.startswith('2.')
    if modern:
        from mcp.server.mcpserver import MCPServer
        from mcp.client import Client
        server=MCPServer('local-nullable-slots')
    else:
        from mcp.server.fastmcp import FastMCP
        server=FastMCP('local-nullable-slots')
    @server.tool()
    def positional(values:list[str|None])->list[str|None]:
        """Return invented slot values in order."""
        return values
    @server.tool()
    def keyed(rows:list[dict[str,str|None]])->list[dict[str,str|None]]:
        """Return explicit invented slot IDs and nullable values."""
        return rows
    def actual(result):
        if isinstance(result,tuple):content,structured=result
        else:
            content=result.content;structured=getattr(result,'structured_content',None) or getattr(result,'structuredContent',None)
            assert not getattr(result,'is_error',False) and not getattr(result,'isError',False)
        return dict(content=[block.text for block in content],structured=structured)
    async def run(call):
        cases=[]
        for values in (['alpha',None,'gamma'],[None,'beta','gamma'],['alpha','beta',None],[None,None],['alpha','beta'],['null',None,'中文'],['',None,' ']):
            rows=[dict(id=f'slot-{i}',value=v) for i,v in enumerate(values)]
            legacy=actual(await call('positional',{'values':values}));explicit=actual(await call('keyed',{'rows':rows}))
            assert legacy['structured']=={'result':values},legacy
            verdict=review(rows,explicit)
            assert verdict['matched'],explicit
            cases.append(dict(approved=rows,raw=legacy,keyed=explicit,receipt=verdict,raw_short=len(legacy['content'])<len(values)))
        return cases
    if modern:
        async with Client(server) as client:cases=await run(client.call_tool)
    else:cases=await run(server.call_tool)
    return dict(mcp=version,pydantic=importlib.metadata.version('pydantic'),cases=cases,short_raw_cases=sum(x['raw_short'] for x in cases))
if __name__=='__main__':print(json.dumps(asyncio.run(study()),sort_keys=True,separators=(',',':'),ensure_ascii=False))
