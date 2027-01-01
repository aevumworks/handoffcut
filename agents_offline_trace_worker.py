import asyncio,importlib.util,json,os,socket,sys
from unittest.mock import patch
def main():
    # Fresh synthetic fixture only, never use real proxy or API credentials.
    for k in list(os.environ):
     if k.lower() in {'all_proxy','http_proxy','https_proxy','no_proxy'} or k.upper().startswith(('OPENAI_','AZURE_OPENAI_')):os.environ.pop(k)
    mode,mechanism,proxy=sys.argv[1:4]
    if proxy=='yes':os.environ['ALL_PROXY']='socks5://127.0.0.1:9'
    if mechanism=='env':os.environ['OPENAI_AGENTS_DISABLE_TRACING']='1'
    assert importlib.util.find_spec('socksio') is None
    attempts=[]
    def denied(*a,**k):attempts.append('network');raise AssertionError('network forbidden in fixture')
    out={'mode':mode,'mechanism':mechanism,'proxy':proxy}
    with patch.object(socket.socket,'connect',denied),patch.object(socket.socket,'connect_ex',denied),patch('socket.getaddrinfo',denied):
     from agents import Agent,RunConfig,Runner,set_tracing_disabled
     from agents.testing import ScriptedModel,assistant_message
     from agents.tracing.processors import BackendSpanExporter
     exporter_initializations=[]
     original=BackendSpanExporter.__init__
     def instrument(self,*args,**kwargs):
      exporter_initializations.append(1);return original(self,*args,**kwargs)
     BackendSpanExporter.__init__=instrument
     model=ScriptedModel([[assistant_message('offline-ok')]])
     agent=Agent(name='Offline test',model=model)
     cfg=RunConfig(tracing_disabled=mechanism=='run')
     async def stream():
      result=Runner.run_streamed(agent,'hello',run_config=cfg)
      async for event in result.stream_events():pass
      return result.final_output
     try:
      if mechanism=='setter':set_tracing_disabled(True)
      if mode=='sync':result=Runner.run_sync(agent,'hello',run_config=cfg).final_output
      elif mode=='async':result=asyncio.run(Runner.run(agent,'hello',run_config=cfg)).final_output
      else:result=asyncio.run(stream())
      out.update(status='pass' if result=='offline-ok' else 'wrong_output')
     except Exception as e:out.update(status='failure',error=type(e).__name__)
     out.update(model_calls=len(model.calls),network_attempts=len(attempts),exporter_initializations=len(exporter_initializations))
    print(json.dumps(out,sort_keys=True))

if __name__=="__main__":main()
