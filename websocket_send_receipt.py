"""Separate WebSocket queue admission, attempted writes and receiver evidence."""
from collections import Counter


def review(approved,admitted,attempts,received):
    def roster(rows,unique):
        if type(rows) is not list or len(rows)>100000 or any(type(x) is not str or not 1<=len(x)<=128 for x in rows) or (unique and len(set(rows))!=len(rows)):
            raise ValueError('bounded literal operation IDs')
        return rows
    required=set(roster(approved,True));sent=roster(admitted,True);peer=Counter(roster(received,False))
    if not set(sent)<=required or not set(peer)<=required or type(attempts) is not list or len(attempts)>100000:raise ValueError('unapproved evidence')
    by_id={i:[] for i in approved}
    for a in attempts:
        if type(a) is not dict or set(a)!={'id','generation','state'} or type(a['id']) is not str or a['id'] not in required or type(a['generation']) is not int or not 1<=a['generation']<=100000 or a['state'] not in ('returned','uncertain'):
            raise ValueError('explicit write outcome')
        by_id[a['id']].append(a)
    states=Counter()
    for ident in approved:
        trace=by_id[ident]
        if len(trace)>1 or peer[ident]>1:state='duplicate_attempt_or_receipt'
        elif peer[ident]==1:state='receiver_observed' if trace else 'receiver_without_attempt'
        elif not trace:state='admitted_without_attempt' if ident in sent else 'not_observed'
        elif trace[0]['state']=='uncertain':state='uncertain_write'
        else:state='local_return_unconfirmed'
        states[state]+=1
    # Positive peer evidence, not send() return, is the criterion here.
    return {'approved':len(approved),'admitted':len(sent),'write_attempts':len(attempts),'receiver_receipts':sum(peer.values()),'states':dict(sorted(states.items())), 'matched':states['receiver_observed']==len(approved) and len(sent)==len(approved)}


def verify_bytes(approved,observed,pin):
    import hashlib,json
    if type(approved) is not bytes or hashlib.sha256(approved).hexdigest()!=pin:raise ValueError('approved plan digest')
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise ValueError('duplicate JSON key')
            result[k]=v
        return result
    def invalid(_):raise ValueError('nonfinite JSON')
    def parse(raw):
        if type(raw) is not bytes or not 1<=len(raw)<=8*1024*1024:raise ValueError('bounded JSON')
        return json.loads(raw.decode('utf8'),object_pairs_hook=unique,parse_constant=invalid)
    plan,got=parse(approved),parse(observed)
    if type(plan) is not dict or set(plan)!={'approved'} or not plan['approved'] or type(got) is not dict or set(got)!={'plan_sha256','admitted','attempts','received'} or got['plan_sha256']!=pin:
        raise ValueError('explicit nonempty plan and bound receiver evidence')
    result=review(plan['approved'],got['admitted'],got['attempts'],got['received'])
    return result|{'uncertain_write_attempts':sum(x['state']=='uncertain' for x in got['attempts']),'plan_sha256':pin,'observed_sha256':hashlib.sha256(observed).hexdigest()}


def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('observed',type=Path);p.add_argument('--require-plan-sha256',required=True);a=p.parse_args()
    def read(path):
        with path.open('rb') as f:return f.read(8*1024*1024+1)
    try:result=verify_bytes(read(a.approved),read(a.observed),a.require_plan_sha256)
    except (OSError,ValueError,RecursionError,OverflowError):p.exit(2,'WebSocket evidence unavailable\n')
    print(json.dumps(result,sort_keys=True));return int(not result['matched'])
if __name__=='__main__':raise SystemExit(main())
