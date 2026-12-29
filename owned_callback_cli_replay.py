"""Actual scheduled callbacks with fixed identity roster and receiver checks."""
import asyncio,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from owned_callback_receipt import FixedRoster

def record(o,i,err=None):return {'owner':o,'call_id':i,'status':'ok' if err is None else 'error','error_type':err}

async def capture():
    expected=[record('a','1'),record('b','1','ValueError'),record('a','2'),record('b','2','ValueError')]
    ledger=FixedRoster(expected);effects=[];refused=[]
    def action(label,fail):
        effects.append(label)
        if fail:raise ValueError('synthetic callback')
    def attempt(o,i,fail=False):
        try:ledger.run(o,i,action,(o,i),fail)
        except ValueError:refused.append((o,i))
    loop=asyncio.get_running_loop()
    for o,i,fail in [('b','1',True),('a','1',False),('a','1',False),('unknown','1',False),('b','2',True),('a','2',False),('a','2',False)]:
        loop.call_soon(attempt,o,i,fail)
    await asyncio.sleep(0);await asyncio.sleep(0)
    assert len(effects)==4 and len(refused)==3 and ledger.receipt()['matched']
    assert ledger.receipt()['attempted_calls']==4 and ledger.receipt()['unsettled_calls']==0
    return expected,ledger.snapshot()

def run():
    expected,rows=asyncio.run(capture());dump=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')).encode();sha=lambda b:hashlib.sha256(b).hexdigest()
    raw=dump({'outcomes':expected});pin=sha(raw);out={'plan_sha256':pin,'outcomes':rows}
    swapped=[dict(r,owner='b' if r['owner']=='a' else 'a') for r in rows]
    cases=[('native',out,pin,0),('reverse_delivery',dict(out,outcomes=rows[::-1]),pin,0),('missing',dict(out,outcomes=rows[:-1]),pin,1),('owner_swap',dict(out,outcomes=swapped),pin,1),('duplicate',dict(out,outcomes=rows+rows[:1]),pin,2),('stale_result',dict(out,plan_sha256='0'*64),pin,2),('stale_approval',out,'0'*64,2)]
    result={}
    with tempfile.TemporaryDirectory() as td:
        p,f=Path(td)/'plan.json',Path(td)/'observed.json';p.write_bytes(raw)
        for label,val,pin_arg,want in cases:
            data=dump(val);f.write_bytes(data)
            r=subprocess.run([sys.executable,'-S','-B',str(Path(__file__).with_name('owned_callback_receipt.py')),str(p),str(f),'--require-plan-sha256',pin_arg],capture_output=True,text=True)
            assert r.returncode==want and p.read_bytes()==raw and f.read_bytes()==data,(label,r.returncode,r.stderr)
            if want<2: assert json.loads(r.stdout)['matched']==(want==0)
            else:assert not r.stdout
            result[label]=r.returncode
    return {'python':sys.version.split()[0],'scheduled_attempts':7,'executed_callbacks':4,'refused_before_callback':3,'cli_decisions':result,'plan_sha256':pin}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
