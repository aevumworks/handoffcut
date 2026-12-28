import asyncio
import unittest

from shared_close import SharedClose


class SharedCloseTests(unittest.IsolatedAsyncioTestCase):
    async def test_two_waiters_cancel_one(self):
        calls = 0
        entered, gate = asyncio.Event(), asyncio.Event()
        async def close():
            nonlocal calls
            calls += 1
            entered.set()
            await gate.wait()
        owner = SharedClose(close)
        self.assertEqual(owner.status, "not_started")
        first = asyncio.create_task(owner.wait(1))
        await entered.wait()
        second = asyncio.create_task(owner.wait(1))
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first
        self.assertEqual(owner.status, "pending")
        self.assertFalse(second.done())
        gate.set()
        await second
        self.assertEqual(owner.status, "callback_returned")
        await owner.wait(1)
        self.assertEqual(calls, 1)

    async def test_timeout_leaves_owned_cleanup_joinable(self):
        gate = asyncio.Event()
        calls = 0
        async def close():
            nonlocal calls
            calls += 1
            await gate.wait()
        owner = SharedClose(close)
        with self.assertRaises(asyncio.TimeoutError):
            await owner.wait(0.01)
        self.assertEqual(owner.status, "pending")
        self.assertEqual(calls, 1)
        gate.set()
        await owner.wait(1)
        self.assertEqual(owner.status, "callback_returned")
        self.assertEqual(calls, 1)

    async def test_failure_is_sticky(self):
        calls = 0
        async def close():
            nonlocal calls
            calls += 1
            raise OSError("fictional")
        owner = SharedClose(close)
        for _ in range(2):
            with self.assertRaises(OSError):
                await owner.wait(1)
        self.assertEqual(owner.status, "owner_failed")
        self.assertEqual(calls, 1)

    async def test_owner_self_cancellation_no_replay(self):
        calls = 0
        async def close():
            nonlocal calls
            calls += 1
            raise asyncio.CancelledError
        owner = SharedClose(close)
        for _ in range(2):
            with self.assertRaises(asyncio.CancelledError):
                await owner.wait(1)
        self.assertEqual(owner.status, "owner_cancelled")
        self.assertEqual(calls, 1)

    async def test_invalid_timeout_does_not_start(self):
        calls = 0
        async def close():
            nonlocal calls
            calls += 1
        owner = SharedClose(close)
        for invalid in (0, -1, True, float("inf"), float("nan"), 3601, 10**400, "1"):
            with self.assertRaises(ValueError):
                await owner.wait(invalid)
        self.assertEqual(owner.status, "not_started")
        self.assertEqual(calls, 0)
        await owner.wait(1)
        self.assertEqual(calls, 1)


if __name__ == "__main__":
    unittest.main()
