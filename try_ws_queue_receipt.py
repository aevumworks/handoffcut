"""No-install trial from independently pinned live-SDK/fake-transport capture."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).parent.resolve();CAPTURE='26077350ef07cebbfd9dce651e3497114e9bdf7783cedeabd3d01384ab845ca1'

def run():
    sha=lambda b:hashlib.sha256(b).hexdigest();dump=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')).encode()
    data=(ROOT/'examples/openai-ws-queue-observed.json').read_bytes()
    if sha(data)!=CAPTURE:raise ValueError('pinned capture changed')
    captured=json.loads(data)['examples'];plan=dump({'approved':['q1','q2','q3','later']});pin=sha(plan)
    cases=[]
    for name,want in [('control',0),('before_peer',1),('after_peer',0)]:
        raw=captured[name];out={'plan_sha256':pin,'admitted':raw['admitted'],'attempts':raw['attempts'],'received':raw['peer_received']};cases.append((name,out,pin,want))
    good=cases[0][1];uncertain=cases[2][1]
    cases+=[('duplicate_attempt',dict(good,attempts=good['attempts']+good['attempts'][:1]),pin,1),('duplicate_peer',dict(good,received=good['received']+good['received'][:1]),pin,1),('peer_without_attempt',dict(good,attempts=good['attempts'][1:]),pin,1),('no_peer',dict(good,received=[]),pin,1),('stale_plan',good,'0'*64,2),('stale_result',dict(uncertain,plan_sha256='0'*64),pin,2)]
    rows={}
    with tempfile.TemporaryDirectory() as td:
        p,f=Path(td)/'approved.json',Path(td)/'observed.json';p.write_bytes(plan)
        for name,out,pin_arg,want in cases:
            observed=dump(out);f.write_bytes(observed)
            r=subprocess.run([sys.executable,'-S','-B',str(ROOT/'websocket_send_receipt.py'),str(p),str(f),'--require-plan-sha256',pin_arg],capture_output=True,text=True)
            if r.returncode!=want or p.read_bytes()!=plan or f.read_bytes()!=observed:raise RuntimeError('unexpected exit or input mutation')
            report=json.loads(r.stdout) if want<2 else None
            rows[name]={'exit':r.returncode,'matched':report['matched'] if report else None,'uncertain_write_attempts':report['uncertain_write_attempts'] if report else None,'states':report['states'] if report else None}
    return {'capture_sha256':CAPTURE,'plan_sha256':pin,'outcomes':rows}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
