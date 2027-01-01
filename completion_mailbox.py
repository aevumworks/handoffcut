"""Single receiver, serialized producer operations and passive completion observers."""
import asyncio
from collections import deque


class ReceiverAbandoned(RuntimeError):
    """Receiver closed before a producer terminal was admitted."""


class CompletionMailbox:
    """Bounded event count; same event loop only, no durable delivery guarantee."""

    def __init__(self, capacity=4):
        if type(capacity) is not int or not 1 <= capacity <= 4096:
            raise ValueError("capacity must be an integer from 1 to 4096")
        self._capacity = capacity
        self._queue = deque()
        self._condition = asyncio.Condition()
        self._completion = asyncio.Event()
        self._outcome = None
        self._producer_busy = False
        self._claimed = False
        self._abandoned = False

    async def _append(self, item):
        async with self._condition:
            if self._producer_busy:
                raise RuntimeError("concurrent producer operations are unsupported")
            if self._abandoned:
                raise ReceiverAbandoned("receiver abandoned mailbox")
            if self._outcome is not None:
                raise RuntimeError("producer already completed")
            self._producer_busy = True
            try:
                await self._condition.wait_for(
                    lambda: len(self._queue) < self._capacity or self._abandoned
                )
                if self._abandoned:
                    raise ReceiverAbandoned("receiver abandoned mailbox")
                self._queue.append(item)
                if item[0] == "terminal":
                    self._outcome = item[1]
                    self._completion.set()
                self._condition.notify_all()
            finally:
                self._producer_busy = False
                self._condition.notify_all()

    async def publish(self, text):
        if not isinstance(text, str):
            raise TypeError("text event required")
        await self._append(("data", text))

    async def finish(self, outcome):
        if outcome not in ("done", "failed", "cancelled"):
            raise ValueError("explicit terminal outcome required")
        await self._append(("terminal", outcome))

    async def wait_finished(self):
        """Wait for admitted terminal, not acknowledgment by the receiver."""
        await self._completion.wait()
        if self._outcome is None:
            raise ReceiverAbandoned("receiver abandoned before terminal admission")
        return self._outcome

    async def receive(self):
        async with self._condition:
            if self._claimed:
                raise RuntimeError("mailbox permits only one receiver")
            self._claimed = True
        terminal_taken = False
        try:
            while True:
                async with self._condition:
                    await self._condition.wait_for(lambda: bool(self._queue))
                    event = self._queue.popleft()
                    terminal_taken = event[0] == "terminal"
                    self._condition.notify_all()
                yield event
                if terminal_taken:
                    return
        finally:
            if not terminal_taken:
                async with self._condition:
                    self._abandoned = True
                    self._completion.set()
                    self._condition.notify_all()
