import unittest
from polling_deadline import poll_until

class Clock:
    def __init__(self,short=False):
        self.t=0;self.starts=[];self.short=short
    def now(self):return self.t
    def sleep(self,n):
        if self.short:self.t+=min(2,n)
        else:self.t+=n
    def fetch(self,remaining):
        self.starts.append(self.t);self.t+=1
        return ("pending",7) if len(self.starts)==1 else ("done","ready")

class MinWaitTests(unittest.TestCase):
    def test_hint_and_early_sleep(self):
        for short in (False,True):
            c=Clock(short)
            r=poll_until(c.fetch,timeout_ns=20,initial_delay_ns=2,max_delay_ns=2,
                clock=c.now,sleep=c.sleep,minimum_wait_ns=lambda p:p)
            self.assertEqual(r["status"],"done")
            self.assertEqual(c.starts,[0,8])
    def test_deadline_and_no_progress(self):
        c=Clock()
        r=poll_until(c.fetch,timeout_ns=8,initial_delay_ns=2,max_delay_ns=2,
                clock=c.now,sleep=c.sleep,minimum_wait_ns=lambda p:p)
        self.assertEqual((r["status"],c.starts),("timeout",[0]))
        c=Clock()
        with self.assertRaises(ValueError):
            poll_until(c.fetch,timeout_ns=20,initial_delay_ns=2,max_delay_ns=2,
                       clock=c.now,sleep=lambda n:None,minimum_wait_ns=lambda p:p)
        for bad in (False,0,-1,2.5,10**20):
            c=Clock()
            with self.assertRaises(ValueError):
                poll_until(c.fetch,timeout_ns=20,initial_delay_ns=2,max_delay_ns=2,
                           clock=c.now,sleep=c.sleep,minimum_wait_ns=lambda p:bad)
            self.assertEqual(c.starts,[0])

    def test_callback_time_and_bounded_partial_sleep(self):
        c=Clock()
        def hint(_):
            c.t+=20
            return 7
        r=poll_until(c.fetch,timeout_ns=20,initial_delay_ns=2,max_delay_ns=2,
                    clock=c.now,sleep=c.sleep,minimum_wait_ns=hint)
        self.assertEqual((r["status"],c.starts),("timeout",[0]))
        c=Clock()
        def slow_sleep(ns):c.t+=1
        with self.assertRaises(ValueError):
            poll_until(c.fetch,timeout_ns=1000,initial_delay_ns=100,max_delay_ns=100,
                clock=c.now,sleep=slow_sleep,minimum_wait_ns=lambda p:100)
        self.assertEqual(c.starts,[0])
