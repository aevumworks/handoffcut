"""Cooperative serialized operations on one owned session handle."""
import asyncio
from session_branch_receipt import expected,assess


class BranchOwner:
    """All operations on this particular handle must go through one owner.

    Not a database mutex, cross-process lock, or sandbox. Do not expose the
    raw handle to other tasks. A cancelled admitted operation may commit:
    wait for its underlying operation to settle before admitting another.
    """
    def __init__(self, session):
        self._session=session
        self._lock=asyncio.Lock()

    async def _serial(self, operation):
        async with self._lock:
            task=asyncio.create_task(operation())
            cancelled=False
            while not task.done():
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError:
                    cancelled=True
                except Exception:
                    break
            if cancelled:
                # Consume the task's outcome, but cancellation does NOT
                # imply rollback and must not silently authorize a retry.
                if not task.cancelled():
                    task.exception()
                raise asyncio.CancelledError()
            return task.result()

    async def switch(self, branch):
        async def op():
            await self._session.switch_to_branch(branch)
        return await self._serial(op)

    async def read(self, branch):
        async def op():
            return await self._session.get_items(branch_id=branch)
        return await self._serial(op)

    async def add(self, branch, items):
        async def op():
            await self._session.switch_to_branch(branch)
            await self._session.add_items(items)
        return await self._serial(op)

    async def _current(self):
        branches=await self._session.list_branches()
        current=[row["branch_id"] for row in branches if row["is_current"]]
        if len(current)!=1:
            raise ValueError("unverified active branch")
        return current[0]

    async def create(self, contract):
        async def op():
            parent=contract["parent"];child=contract["child"];turn=contract["turn"]
            await self._session.switch_to_branch(parent)
            actual_parent=await self._current()
            before=await self._session.get_items(branch_id=parent)
            if actual_parent!=parent or expected(parent,child,turn,before)!=contract:
                raise ValueError("branch intent or source changed before admission")
            returned=False
            try:
                returned=(await self._session.create_branch_from_turn(turn,child))==child
            except ValueError:
                pass
            after=await self._current()
            items=await self._session.get_items(branch_id=after)
            preserved=await self._session.get_items(branch_id=parent)
            return assess(contract,{"parent_before":actual_parent,"source_before":before,
                "requested_turn":turn,"child_after":after,"child_items":items,
                "source_after":preserved,"returned":returned})
        return await self._serial(op)
