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
