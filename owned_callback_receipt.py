"""Capture outcome-only records from explicitly owned synchronous callbacks."""
import inspect


def invoke(owner,call_id,callback,emit,*args,**kwargs):
    """Invoke a synchronous notification callback, recording one outcome.

    The owner explicitly opts into reporting ordinary exceptions to emit,
    not propagation through the loop's general exception handler. Return
    values are ignored; exceptions are never stored in the record. Do not
    use for coroutine functions, task/future results, or callbacks whose
    return values or tracebacks are needed by the caller.
    """
    if any(type(x) is not str or not 1<=len(x)<=128 for x in (owner,call_id)) or not callable(callback) or not callable(emit) or inspect.iscoroutinefunction(callback):
        raise ValueError('owned synchronous callback required')
    try:
        callback(*args,**kwargs)
    except Exception as exc:
        result={'owner':owner,'call_id':call_id,'status':'error','error_type':type(exc).__name__}
    else:
        result={'owner':owner,'call_id':call_id,'status':'ok','error_type':None}
    # A sink failure is not a callback failure. The original exception and
    # its traceback no longer belong to the active except block here.
    emit(result)


def review(expected,observed):
    """Compare exact explicit owner/call rosters and outcome-only records."""
    def index(rows):
        if type(rows) is not list or len(rows)>100000:raise ValueError('bounded outcome roster')
        out={}
        for row in rows:
            if type(row) is not dict or set(row)!={'owner','call_id','status','error_type'}:raise ValueError('outcome fields')
            key=tuple(row[k] for k in ('owner','call_id'))
            if any(type(x) is not str or not 1<=len(x)<=128 for x in key) or key in out:raise ValueError('unique owner and call ID')
            status,kind=row['status'],row['error_type']
            if not ((status=='ok' and kind is None) or (status=='error' and type(kind) is str and 1<=len(kind)<=256)):
                raise ValueError('outcome state')
            out[key]=(status,kind)
        return out
    a,b=index(expected),index(observed)
    return {'matched':a==b,'expected_calls':len(a),'observed_calls':len(b),'missing_calls':len(a.keys()-b.keys()),'unexpected_calls':len(b.keys()-a.keys()),'wrong_outcomes':sum(a[k]!=b[k] for k in a.keys()&b.keys())}


class FixedRoster:
    """Single-threaded, in-process fixed-owner notification roster.

    Reserve an attempt before entering user code; a failed delivery or an
    interrupted attempt is NOT evidence that retry is safe. This class is
    neither thread-safe nor durable across process restarts.
    """
    def __init__(self,expected):
        review(expected,[])
        self._expected=[dict(r) for r in expected]
        self._allowed={(r['owner'],r['call_id']) for r in self._expected}
        self._attempted=set();self._records={}

    def run(self,owner,call_id,callback,*args,**kwargs):
        if any(type(x) is not str for x in (owner,call_id)):raise ValueError('literal call identity required')
        key=(owner,call_id)
        if key not in self._allowed or key in self._attempted:raise ValueError('unapproved or repeated callback')
        self._attempted.add(key)
        def save(record):
            review([], [record]) # strict record shape; no exception graph
            self._records[key]=dict(record)
        invoke(owner,call_id,callback,save,*args,**kwargs)

    def snapshot(self):
        return [dict(r) for r in self._records.values()]

    def receipt(self):
        return review(self._expected,self.snapshot())|{'attempted_calls':len(self._attempted),'unsettled_calls':len(self._attempted)-len(self._records)}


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
    if type(plan) is not dict or set(plan)!={'outcomes'} or type(got) is not dict or set(got)!={'plan_sha256','outcomes'} or got['plan_sha256']!=pin:
        raise ValueError('explicit bound outcome roster')
    return review(plan['outcomes'],got['outcomes'])|{'plan_sha256':pin,'observed_sha256':hashlib.sha256(observed).hexdigest()}


def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('observed',type=Path);p.add_argument('--require-plan-sha256',required=True);a=p.parse_args()
    def read(path):
        with path.open('rb') as f:return f.read(8*1024*1024+1)
    try:result=verify_bytes(read(a.approved),read(a.observed),a.require_plan_sha256)
    except (OSError,ValueError,RecursionError,OverflowError):p.exit(2,'callback evidence unavailable\n')
    print(json.dumps(result,sort_keys=True));return int(not result['matched'])
if __name__=='__main__':raise SystemExit(main())
