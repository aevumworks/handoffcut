"""Cooperative local shared-work lifetime with independently bounded waiters."""
import asyncio
from dataclasses import dataclass
from collections.abc import Awaitable, Callable
from typing import Any


@dataclass
class _Flight:
    task: asyncio.Task
    settled: asyncio.Event
    waiters: int = 0
    closing: bool = False


class SharedInflight:
    """Share pending local work by caller-supplied exact compatibility key.

    No caching, remote service or automatic retry. The work owner is independent
    of any single waiter; the last departing waiter requests cooperative
    cancellation. While that owner settles, a new generation for the same key
    cannot start. Use on one event loop. Results are shared values, not leases
    on the lifetime of a resource after return.
    """
    def __init__(self, work: Callable[[str], Awaitable[Any]], *, max_keys=128):
        if not callable(work) or type(max_keys) is not int or not 1<=max_keys<=4096:
            raise ValueError('bounded work pool required')
        self._work=work
        self._limit=max_keys
        self._flights={}
        self._loop=None

    async def _owner(self,key):
        return await self._work(key)

    def _done(self,key,flight):
        # Consume only the task exception to avoid an orphaned warning; the
        # actual result/exception remains available to its current waiters.
        if not flight.task.cancelled():
            flight.task.exception()
        flight.settled.set()
        if flight.waiters==0 and self._flights.get(key) is flight:
            del self._flights[key]

    async def _join(self,key):
        while True:
            flight=self._flights.get(key)
            if flight is not None and flight.closing:
                await flight.settled.wait()
                continue
            if flight is None:
                if len(self._flights)>=self._limit:
                    raise RuntimeError('active key budget reached')
                task=self._loop.create_task(self._owner(key))
                flight=_Flight(task,asyncio.Event())
                self._flights[key]=flight
                task.add_done_callback(lambda _task,k=key,f=flight:self._done(k,f))
            flight.waiters+=1
            try:
                return await asyncio.shield(flight.task)
            finally:
                flight.waiters-=1
                if flight.waiters==0:
                    if flight.task.done():
                        if self._flights.get(key) is flight:del self._flights[key]
                    else:
                        flight.closing=True
                        flight.task.cancel()

    async def get(self,key,timeout=10.0):
        if type(key) is not str or not key or len(key)>256 or type(timeout) not in (float,int) or not 0<timeout<=3600:
            raise ValueError('exact key and finite positive waiter timeout')
        loop=asyncio.get_running_loop()
        if self._loop is not None and self._loop is not loop:
            raise RuntimeError('pool belongs to another event loop')
        self._loop=loop
        return await asyncio.wait_for(self._join(key),timeout)

    def snapshot(self):
        """Read local pending generations; not proof of remote settlement."""
        return {k:{'waiters':f.waiters,'closing':f.closing,'settled':f.task.done()} for k,f in sorted(self._flights.items())}
