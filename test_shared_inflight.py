import asyncio,itertools,unittest
from shared_inflight import SharedInflight

async def wait_count(pool,key,n):
    for _ in range(100):
        if pool.snapshot().get(key,{}).get('waiters')==n:return
        await asyncio.sleep(0)
    raise AssertionError('waiters never joined')

class SharedInflightTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_subsets_and_orders(self):
        # Actual asyncio events; no resource, service, or model.
        for n in (2,3,4):
            for gone in itertools.product((False,True),repeat=n):
                for reverse in (False,True):
                    entered,finish,settled=asyncio.Event(),asyncio.Event(),asyncio.Event()
                    calls=0
                    async def work(key):
                        nonlocal calls
                        calls+=1;entered.set()
                        try:await finish.wait();return key
                        finally:settled.set()
                    pool=SharedInflight(work)
                    tasks=[asyncio.create_task(pool.get('compatible')) for _ in range(n)]
                    await entered.wait();await wait_count(pool,'compatible',n)
                    order=list(range(n))
                    if reverse:order.reverse()
                    for i in order:
                        if gone[i]:
                            tasks[i].cancel()
                            with self.assertRaises(asyncio.CancelledError):await tasks[i]
                    remaining=sum(not x for x in gone)
                    if remaining:
                        self.assertEqual(pool.snapshot()['compatible']['waiters'],remaining)
                        self.assertFalse(settled.is_set())
                        finish.set()
                        self.assertEqual(await asyncio.gather(*(t for t,g in zip(tasks,gone) if not g)),['compatible']*remaining)
                    else:
                        await asyncio.wait_for(settled.wait(),1)
                    await asyncio.sleep(0)
                    self.assertEqual(calls,1);self.assertEqual(pool.snapshot(),{})
    async def test_incompatible_keys_independent(self):
        gates={k:asyncio.Event() for k in ('rev1','rev2')}
        async def work(key):await gates[key].wait();return key
        pool=SharedInflight(work)
        a=asyncio.create_task(pool.get('rev1'));b=asyncio.create_task(pool.get('rev2'))
        await wait_count(pool,'rev1',1);await wait_count(pool,'rev2',1)
        a.cancel()
        with self.assertRaises(asyncio.CancelledError):await a
        self.assertFalse(b.done());gates['rev2'].set()
        self.assertEqual(await b,'rev2')
    async def test_no_overlap_until_previous_owner_settles(self):
        entered,cleanup,allow_cleanup,new_entered=[asyncio.Event() for _ in range(4)]
        calls=active=peak=0
        async def work(key):
            nonlocal calls,active,peak
            calls+=1;active+=1;peak=max(peak,active)
            try:
                if calls==1:
                    entered.set()
                    try:await asyncio.Event().wait()
                    finally:cleanup.set();await allow_cleanup.wait()
                new_entered.set();return calls
            finally:active-=1
        pool=SharedInflight(work)
        first=asyncio.create_task(pool.get('k'));await entered.wait()
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):await first
        await cleanup.wait();self.assertTrue(pool.snapshot()['k']['closing'])
        second=asyncio.create_task(pool.get('k'))
        for _ in range(5):await asyncio.sleep(0)
        self.assertFalse(new_entered.is_set())
        allow_cleanup.set();self.assertEqual(await second,2);self.assertEqual(peak,1)
    async def test_timeout_does_not_cancel_other_waiter(self):
        entered,finish=asyncio.Event(),asyncio.Event()
        async def work(key):entered.set();await finish.wait();return key
        pool=SharedInflight(work)
        a=asyncio.create_task(pool.get('k',.05));await entered.wait()
        b=asyncio.create_task(pool.get('k',1));await wait_count(pool,'k',2)
        with self.assertRaises(asyncio.TimeoutError):await a
        self.assertFalse(b.done());finish.set();self.assertEqual(await b,'k')
    async def test_waiter_timeout_while_owner_settles(self):
        entered,cleanup,allow=[asyncio.Event() for _ in range(3)]
        calls=0
        async def work(key):
            nonlocal calls
            calls+=1
            if calls==1:
                entered.set()
                try:await asyncio.Event().wait()
                finally:cleanup.set();await allow.wait()
            return calls
        pool=SharedInflight(work)
        first=asyncio.create_task(pool.get('k'));await entered.wait()
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):await first
        await cleanup.wait()
        with self.assertRaises(asyncio.TimeoutError):await pool.get('k',.02)
        self.assertEqual(calls,1)
        allow.set()
        self.assertEqual(await pool.get('k',1),2)
        self.assertEqual(pool.snapshot(),{})
    async def test_failure_shared_then_explicit_new_generation(self):
        gate=asyncio.Event();calls=0
        async def work(key):
            nonlocal calls
            calls+=1;await gate.wait();raise ValueError('fictional local failure')
        pool=SharedInflight(work)
        a=asyncio.create_task(pool.get('k'));b=asyncio.create_task(pool.get('k'))
        await wait_count(pool,'k',2);gate.set()
        result=await asyncio.gather(a,b,return_exceptions=True)
        self.assertTrue(all(isinstance(x,ValueError) for x in result));self.assertEqual(calls,1)
        with self.assertRaises(ValueError):await pool.get('k')
        self.assertEqual(calls,2)
    async def test_invalid_and_limit(self):
        gate=asyncio.Event()
        async def work(key):await gate.wait();return key
        pool=SharedInflight(work,max_keys=1)
        for k,to in [('',1),('k',True),('k',float('nan'))]:
            with self.assertRaises(ValueError):await pool.get(k,to)
        a=asyncio.create_task(pool.get('a'));await wait_count(pool,'a',1)
        with self.assertRaises(RuntimeError):await pool.get('b')
        gate.set();await a
if __name__=='__main__':unittest.main()
