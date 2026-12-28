"""Local monotonic polling adapter trial: no SDK, network or real sleep."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from polling_deadline import poll_until

class Fake:
    def __init__(self,states,durations,sleep_extra=0):
        self.time=0;self.states=states;self.durations=durations;self.sleep_extra=sleep_extra
        self.budgets=[];self.sleeps=[]
    def clock(self):return self.time
    def fetch(self,budget):
        i=len(self.budgets);self.budgets.append(budget);self.time+=self.durations[min(i,len(self.durations)-1)]
        return self.states[min(i,len(self.states)-1)],"payload"
    def sleep(self,n):
        self.sleeps.append(n);self.time+=n+self.sleep_extra

def trial():
    cases=[
        ("never_done",["pending"],[0],0,20,"timeout",4),
        ("done_first",["done"],[0],0,20,"done",1),
        ("done_second",["pending","done"],[1],0,20,"done",2),
        ("slow_request",["pending"],[6],0,20,"timeout",2),
        ("late_success",["done"],[10],0,20,"timeout",1),
        ("late_error",["failed"],[11],0,20,"timeout",1),
        ("failed_first",["failed"],[1],0,20,"failed",1),
        ("sleep_overshoot",["pending"],[0],9,20,"timeout",1),
        ("attempt_limit",["pending"],[0],0,2,"attempt_limit",2),
    ]
    results=[]
    for name,states,durations,extra,limit,status,count in cases:
        f=Fake(states,durations,extra)
        r=poll_until(f.fetch,timeout_ns=10,initial_delay_ns=2,max_delay_ns=4,max_attempts=limit,clock=f.clock,sleep=f.sleep)
        assert (r["status"],r["attempts"])==(status,count),(name,r)
        assert all(row["start_ns"]<10 and row["remaining_ns"]==10-row["start_ns"] for row in r["trace"])
        assert all(a>=b for a,b in zip(f.budgets,f.budgets[1:]))
        if status=="timeout":assert r["payload"] is None
        if status in ("done","failed"):assert r["elapsed_ns"]<10 and r["payload"]=="payload" and len(f.sleeps)==count-1
        results.append({"case":name,"status":status,"attempts":count,"sleeps":len(f.sleeps),"elapsed_ns":r["elapsed_ns"]})
    # Independent exhaustive clock-progress integer cases.
    totals=0
    for timeout in range(1,21):
        for request_time in range(0,8):
            for done in range(1,6):
                f=Fake(["pending"]*(done-1)+["done"],[request_time])
                r=poll_until(f.fetch,timeout_ns=timeout,initial_delay_ns=1,max_delay_ns=4,clock=f.clock,sleep=f.sleep)
                current=0;delay=1;attempt=0
                while current<timeout:
                    attempt+=1;current+=request_time
                    if current>=timeout:expected="timeout";break
                    if attempt==done:expected="done";break
                    current+=min(delay,timeout-current);delay=min(4,(delay*3+1)//2)
                else:expected="timeout"
                assert r["status"]==expected and r["attempts"]==attempt
                totals+=1
    # Compare the same 900-second time budget with the actual SDK
    # fake-time cases. These callbacks intentionally do not preempt.
    sec=1_000_000_000
    comparable=[]
    for name,duration,done in (("never_done",0,None),("done_first",0,1),("done_late",0,55),("slow_requests",7,None)):
        f=Fake((["pending"]*(done-1)+["done"]) if done else ["pending"],[duration*sec])
        r=poll_until(f.fetch,timeout_ns=900*sec,clock=f.clock,sleep=f.sleep)
        assert all(t["start_ns"]<900*sec for t in r["trace"])
        assert r["status"]==("done" if name=="done_first" else "timeout")
        comparable.append({"case":name,"status":r["status"],"attempts":r["attempts"],"elapsed_ms":r["elapsed_ns"]//1_000_000,
                           "requests_at_or_after_900":0,"sleeps":len(f.sleeps)})
    # A transport exception is not retried; a broken clock is refused.
    def fail(_):raise LookupError("transport")
    try:poll_until(fail,timeout_ns=100,clock=lambda:0,sleep=lambda ns:None)
    except LookupError:pass
    else:raise AssertionError("transport exception swallowed")
    ticks=iter([1,0])
    try:poll_until(fail,timeout_ns=100,clock=lambda:next(ticks),sleep=lambda ns:None)
    except ValueError:pass
    else:raise AssertionError("decreasing clock")
    return {"comparable_900_second_cases":comparable,"cases":results,"generated_cases":totals,"network_requests":0,"real_sleep_calls":0}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
