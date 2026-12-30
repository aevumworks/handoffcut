"""Offline comparison of ordinary Responses event parsing on installed SDK releases."""
import argparse, asyncio, hashlib, json, statistics, time, sys, ssl, warnings
import httpx2, openai, pydantic
from openai._models import construct_type
from openai.types.responses import ResponseStreamEvent
from typing import get_args

warnings.filterwarnings('ignore',category=UserWarning)
BASE={'id':'synthetic-response','object':'response','created_at':0.0,'model':'fixture','output':[],'parallel_tool_calls':True,'tool_choice':'auto','tools':[],'status':'completed'}
VALID=[{'type':'response.output_text.delta','sequence_number':0,'delta':'x','item_id':'fixture-item','output_index':0,'content_index':0,'logprobs':[]},
       {'type':'response.function_call_arguments.delta','sequence_number':1,'delta':'{}','item_id':'fixture-item','output_index':0},
       {'type':'response.reasoning_summary_text.delta','sequence_number':2,'delta':'a','item_id':'fixture-item','output_index':0,'summary_index':0},
       {'type':'response.completed','sequence_number':3,'response':BASE}]
EDGE=[{**VALID[0],'logprobs':None},{k:v for k,v in VALID[0].items() if k!='delta'},{**VALID[3],'response':{**BASE,'text':{'format':{'type':'json_schema','name':'fixture','strict':True}}}},{'type':'response.synthetic_future','sequence_number':4,'payload':'fictional'}]
TLS=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
def offline(event,args):
 if event in {'socket.connect','socket.getaddrinfo'}:raise AssertionError('no service networking')

def project(o):
 if hasattr(o,'model_dump'): return (type(o).__name__,o.model_dump(mode='json',exclude_unset=True))
 return (type(o).__name__,o)

def body(rows):return ''.join('event: '+e['type']+'\ndata: '+json.dumps(e,separators=(',',':'))+'\n\n' for e in rows).encode()
def serve(payload):
 def f(req):
  assert req.url.host=='127.0.0.1' and req.url.port==1 and req.method=='POST'
  return httpx2.Response(200,headers={'content-type':'text/event-stream'},content=payload)
 return f

def sync(rows):
 with httpx2.Client(transport=httpx2.MockTransport(serve(body(rows))),verify=TLS,trust_env=False) as http:
  with openai.OpenAI(api_key='fictional',base_url='http://127.0.0.1:1/v1',max_retries=0,http_client=http) as client:
   with client.responses.create(model='fixture',input='fictional',stream=True) as stream:return [project(e) for e in stream]

async def async_(rows):
 f=serve(body(rows))
 async def a(req):return f(req)
 async with httpx2.AsyncClient(transport=httpx2.MockTransport(a),verify=TLS,trust_env=False) as http:
  async with openai.AsyncOpenAI(api_key='fictional',base_url='http://127.0.0.1:1/v1',max_retries=0,http_client=http) as client:
   stream=await client.responses.create(model='fixture',input='fictional',stream=True)
   async with stream:return [project(e) async for e in stream]

def median_cpu(fn, count=2000, repeats=5):
 vals=[]
 for _ in range(repeats):
  start=time.process_time_ns();fn();vals.append((time.process_time_ns()-start)/count/1000)
 return {'median_us':round(statistics.median(vals),3),'trials_us':[round(x,3) for x in vals]}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--semantic-only",action="store_true");args=parser.parse_args()
 with asyncio.Runner() as runner:
  runner.get_loop();sys.addaudithook(offline)
  union=get_args(ResponseStreamEvent)[0]
  if hasattr(pydantic,"TypeAdapter"):
   strict=pydantic.TypeAdapter(union);strict_valid=[type(strict.validate_python(e)).__name__ for e in VALID]
  else:strict_valid=[type(pydantic.parse_obj_as(union,e)).__name__ for e in VALID]
  parsed=[project(construct_type(type_=ResponseStreamEvent,value=e)) for e in VALID+EDGE]
  sync_edges=sync(VALID+EDGE);async_edges=runner.run(async_(VALID+EDGE));assert parsed==sync_edges==async_edges
  for _ in range(100):
   for e in VALID:construct_type(type_=ResponseStreamEvent,value=e)
  rows=[{**VALID[i%4],'sequence_number':i} for i in range(2000)]
  def parser():
   for e in rows:construct_type(type_=ResponseStreamEvent,value=e)
  s=sync(rows);a=runner.run(async_(rows));assert s==a and len(s)==2000
  report={'versions':{'openai':openai.__version__,'pydantic':pydantic.__version__},'strict_valid':strict_valid,'semantic':parsed,'count':len(s),'full_sha256':hashlib.sha256(json.dumps(s,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
  if not args.semantic_only:report.update({'parser':median_cpu(parser),'sync':median_cpu(lambda: sync(rows)),'async':median_cpu(lambda: runner.run(async_(rows)))})
 print(json.dumps(report,indent=2,sort_keys=True))

if __name__=="__main__":main()
