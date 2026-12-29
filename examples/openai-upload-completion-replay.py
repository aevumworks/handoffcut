"""Native OpenAI 3.76.1 synthetic completion/readback replay; no network."""
import json, hashlib
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from upload_completion_receipt import review
import httpx2,openai
from openai import OpenAI,APIResponseValidationError
payload=b'fixture-data'
sha=lambda b:hashlib.sha256(b).hexdigest()
MISSING=object()
cases=[('known_exact',len(payload),payload,'file_fixture'),('unknown_exact',None,payload,'file_fixture'),('unknown_wrong',None,b'changed-data','file_fixture'),('zero_nonempty',0,payload,'file_fixture'),('missing_exact',MISSING,payload,'file_fixture'),('string_exact',str(len(payload)),payload,'file_fixture'),('wrong_identity',len(payload),payload,'file_other'),('known_wrong',len(payload),b'changed-data','file_fixture')]
res=[]
contract={'upload_id':'upload_fixture','file_id':'file_fixture','bytes':len(payload),'sha256':sha(payload)}
contract_raw=json.dumps(contract,sort_keys=True).encode()
for strict in (False,True):
 for label,reported,received,identity in cases:
  wire=[]; observation={}
  def handle(request):
   assert request.url.host=='uploads.invalid'
   wire.append([request.method,request.url.path])
   if request.method=='POST':
    assert request.url.path=='/v1/uploads/upload_fixture/complete'
    assert json.loads(request.content)=={'part_ids':['part_fixture']}
    file={'id':identity,'object':'file','created_at':1,'filename':'fixture.jsonl','purpose':'batch','status':'processed'}
    if reported is not MISSING:file['bytes']=reported
    observation['upload']={'id':'upload_fixture','object':'upload','bytes':len(payload),'created_at':1,'expires_at':3601,'filename':'fixture.jsonl','purpose':'batch','status':'completed','file':file}
    return httpx2.Response(200,json=observation['upload'])
   assert request.method=='GET' and request.url.path=='/v1/files/file_fixture/content'
   observation['receiver']={'file_id':'file_fixture','sha256':sha(received),'bytes':len(received)}
   return httpx2.Response(200,content=received,headers={'content-type':'application/octet-stream'})
  with OpenAI(api_key='offline-fixture',base_url='https://uploads.invalid/v1',max_retries=0,_strict_response_validation=strict,http_client=httpx2.Client(transport=httpx2.MockTransport(handle),trust_env=False)) as cli:
   try:
    out=cli.uploads.complete('upload_fixture',part_ids=['part_fixture']); parsed={'status':'returned','size':out.file.bytes,'id':out.file.id}
   except APIResponseValidationError:
    parsed={'status':'validation_error'}
   # Read the independent, pre-approved receiver ID in the synthetic fixture, never a returned wrong ID.
   actual=cli.files.content('file_fixture').content
   assert actual==received
  observed={'capture_complete':True,'completion_request':dict(zip(('method','path'),wire[0])),
            'completion_status':200,'upload':observation['upload'],
            'receiver_request':dict(zip(('method','path'),wire[1])),'receiver_status':200,
            'sdk_outcome':parsed['status']}
  assert len(wire)==2
  receipt=review(contract_raw,json.dumps(observed,sort_keys=True).encode(),actual,sha(contract_raw))
  assert receipt['matched'] == (label in ('known_exact','unknown_exact'))
  assert receipt['receiver_bytes_match'] == (label not in ('unknown_wrong','known_wrong'))
  res.append({'case':label,'strict':strict,'sdk':parsed,'receipt':receipt})
print(json.dumps({'sdk':openai.__version__,'httpx2':httpx2.__version__,'approved':contract,'rows':res},indent=2,sort_keys=True))
