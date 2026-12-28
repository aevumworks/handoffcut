"""Cooperative monotonic polling with explicit remaining transport budget."""
import time

MAX_TIMEOUT_NS=24*60*60*1_000_000_000
MAX_ATTEMPTS=10000

def poll_until(fetch,*,timeout_ns,initial_delay_ns=1_000_000_000,
               max_delay_ns=20_000_000_000,max_attempts=MAX_ATTEMPTS,
               clock=time.monotonic_ns,sleep=lambda ns:time.sleep(ns/1_000_000_000)):
    """fetch(remaining_ns) -> (pending|done|failed, payload); no hard preemption.

    Exceptions propagate; the caller must supply transport timeouts and
    decide whether retry or remote cancellation is appropriate.
    """
    if (any(type(v)!=int for v in (timeout_ns,initial_delay_ns,max_delay_ns,max_attempts))
        or not 1<=timeout_ns<=MAX_TIMEOUT_NS or not 1<=initial_delay_ns<=max_delay_ns<=MAX_TIMEOUT_NS
        or not 1<=max_attempts<=MAX_ATTEMPTS):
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
        wait=min(delay,deadline-end)
        sleep(wait)
        delay=min(max_delay_ns,(delay*3+1)//2)
