import functools
import hashlib
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from small_schedule_receipt import graph,optimum,review
from small_schedule_example import plan,schedule

SCRIPT=Path(__file__).with_name("small_schedule_receipt.py")


def tick_oracle(durations,deps):
    """Independent discrete time-step DP; permit new starts on every tick."""
    full=(1<<len(durations))-1
    @functools.lru_cache(None)
    def check(done,live):
        if done==full:
            return 0
        occupied={i for i,left in live}
        free=2-len(live)
        ready=[i for i in range(len(durations)) if not done&(1<<i) and i not in occupied
               and not deps[i]&~done]
        results=[]
        for n in range(min(free,len(ready))+1):
            for start in itertools.combinations(ready,n):
                now=list(live)+[(i,durations[i]) for i in start]
                if not now:
                    continue
                mask=done
                carry=[]
                for i,left in now:
                    if left==1:mask|=1<<i
                    else:carry.append((i,left-1))
                results.append(1+check(mask,tuple(sorted(carry))))
        return min(results)
    return check(0,())


class SmallSchedule(unittest.TestCase):
    def test_two_policy_counterexamples(self):
        for ds,want in [([1,3,2,2,4],(7,6,6)),([1,5,3,2,5],(8,9,8))]:
            p=plan(ds);one=review(p,schedule(p,"unique"));two=review(p,schedule(p,"path"))
            self.assertTrue(one["feasible"] and two["feasible"])
            self.assertEqual((one["makespan"],two["makespan"],one["optimum"]),want)

    def test_random_time_tick_oracle(self):
        rng=random.Random(17)
        for _ in range(180):
            n=rng.randrange(1,7)
            p=dict(tasks=[dict(id=str(i),duration=rng.randrange(1,5),
                        depends_on=[str(j) for j in range(i) if rng.random()<0.3]) for i in range(n)])
            _,d,dep=graph(p)
            self.assertEqual(optimum(d,dep)[0],tick_oracle(d,dep))

    def test_trace_and_cli(self):
        p=plan([1,3,2,2,4]);good=schedule(p,"path");bad=schedule(p,"unique")
        wrong=json.loads(json.dumps(good));wrong[0]["start"]+=1
        self.assertFalse(review(p,wrong)["feasible"])
        with self.assertRaises(ValueError):
            review(p,good[:-1])
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);a=d/"plan.json";b=d/"trace.json"
            a.write_text(json.dumps(p));pin=hashlib.sha256(a.read_bytes()).hexdigest()
            cmd=[sys.executable,"-I","-S",str(SCRIPT),str(a),str(b),"--plan-sha256",pin]
            for trace,code in ((good,0),(bad,1),(wrong,1)):
                b.write_text(json.dumps(trace))
                self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,code)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
