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
