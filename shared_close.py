"""One retained async close owner; multiple independently bounded waiters."""
import asyncio
from collections.abc import Awaitable, Callable


class SharedClose:
    """Own exactly one local close callback; never silently restart it.

    Waiter cancellation/timeout does not cancel the owner. A successful
    callback is only local completion, not independent remote settlement.
    Construct and use on one event loop; retain the instance to join it.
    """

    def __init__(self, close: Callable[[], Awaitable[None]]):
        if not callable(close):
            raise TypeError("close must be callable")
        self._close = close
        self._task: asyncio.Task[None] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    async def _run(self):
        await self._close()

    @staticmethod
    def _observe(task):
        # Mark exceptions retrieved even if every waiter left. The Task
        # retains its result/exception for later explicit waiters.
        if not task.cancelled():
            task.exception()

    async def wait(self, timeout: float = 10.0):
        if type(timeout) not in (float, int) or not 0 < timeout <= 3600:
            raise ValueError("finite positive waiter timeout <= 3600 seconds required")
        loop = asyncio.get_running_loop()
        if self._loop is not None and loop is not self._loop:
            raise RuntimeError("shared close belongs to another event loop")
        if self._task is None:
            self._loop = loop
            self._task = loop.create_task(self._run())
            self._task.add_done_callback(self._observe)
        # wait_for(shield(...)) bounds only the waiter, never the actual
        # delegated cleanup. The owner may continue and must be retained.
        await asyncio.wait_for(asyncio.shield(self._task), timeout)

    @property
    def status(self):
        task = self._task
        if task is None:
            return "not_started"
        if not task.done():
            return "pending"
        if task.cancelled():
            return "owner_cancelled"
        return "owner_failed" if task.exception() is not None else "callback_returned"
