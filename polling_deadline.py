"""Cooperative monotonic polling with explicit remaining transport budget."""
import time

MAX_TIMEOUT_NS=24*60*60*1_000_000_000
MAX_ATTEMPTS=10000

def poll_until(fetch,*,timeout_ns,initial_delay_ns=1_000_000_000,
               max_delay_ns=20_000_000_000,max_attempts=MAX_ATTEMPTS,
               clock=time.monotonic_ns,sleep=lambda ns:time.sleep(ns/1_000_000_000),
               minimum_wait_ns=None):
    """fetch(remaining_ns) -> (pending|done|failed, payload); no hard preemption.

    Exceptions propagate; the caller must supply transport timeouts and
    decide whether retry or remote cancellation is appropriate.
    Optional minimum_wait_ns(payload) returns None or a bounded positive
    integer minimum delay from a pending response. It is a caller policy,
    not an interpretation of any provider header. No request is admitted
    before that delay or at/after the deadline; terminal results remain strict.
    """
    if (any(type(v)!=int for v in (timeout_ns,initial_delay_ns,max_delay_ns,max_attempts))
        or not 1<=timeout_ns<=MAX_TIMEOUT_NS or not 1<=initial_delay_ns<=max_delay_ns<=MAX_TIMEOUT_NS
        or not 1<=max_attempts<=MAX_ATTEMPTS
        or (minimum_wait_ns is not None and not callable(minimum_wait_ns))):
        raise ValueError("bounded integer nanosecond policy required")
    last=None
    def now():
        nonlocal last
        current=clock()
        if type(current)!=int or current<0 or (last is not None and current<last):raise ValueError("monotonic clock invalid")
        last=current
        return current
    origin=now();deadline=origin+timeout_ns;delay=initial_delay_ns
    trace=[]
    def result(status,payload=None):
        return {"status":status,"payload":payload,"attempts":len(trace),"elapsed_ns":last-origin,"trace":trace}
    while True:
        start=now()
        if start>=deadline:return result("timeout")
        if len(trace)>=max_attempts:return result("attempt_limit")
        remaining=deadline-start
        state,payload=fetch(remaining)
        end=now()
        if state not in ("pending","done","failed"):raise ValueError("unsupported polling state")
        trace.append({"start_ns":start-origin,"end_ns":end-origin,"remaining_ns":remaining,"state":state})
        if end>=deadline:return result("timeout")
        if state!="pending":return result(state,payload)
        if len(trace)>=max_attempts:return result("attempt_limit")
        if minimum_wait_ns is None:
            wait=min(delay,deadline-end)
            sleep(wait)
        else:
            hint=minimum_wait_ns(payload)
            if hint is not None and (type(hint)!=int or not 1<=hint<=MAX_TIMEOUT_NS):
                raise ValueError("unsupported caller minimum wait")
            stop=min(deadline,end+max(delay,hint or 0))
            before=now()
            for _ in range(64):
                if before>=stop:break
                sleep(stop-before)
                after=now()
                if after<=before:raise ValueError("sleep did not advance monotonic time")
                before=after
            else:
                if before<stop:raise ValueError("sleep progress budget exhausted")
        delay=min(max_delay_ns,(delay*3+1)//2)
