import asyncio
import unittest
from completion_mailbox import CompletionMailbox, ReceiverAbandoned


class CompletionMailboxTests(unittest.IsolatedAsyncioTestCase):
    async def test_passive_observer_and_cancellation(self):
        b=CompletionMailbox(1)
        a=asyncio.create_task(b.wait_finished())
        c=asyncio.create_task(b.wait_finished())
        await asyncio.sleep(0)
        a.cancel()
        await asyncio.gather(a,return_exceptions=True)
        await b.finish("failed")
        self.assertEqual(await c,"failed")
        self.assertEqual([x async for x in b.receive()],[("terminal","failed")])

    async def test_completion_does_not_claim_receiver_delivery(self):
        b=CompletionMailbox(2)
        await b.publish("A")
        await b.finish("done")
        self.assertEqual(await b.wait_finished(),"done")
        self.assertEqual([x async for x in b.receive()],[("data","A"),("terminal","done")])

    async def test_receiver_abandon_wakes_blocked_producer(self):
        b=CompletionMailbox(1)
        await b.publish("A")
        reader=b.receive()
        self.assertEqual(await anext(reader),("data","A"))
        await b.publish("B")
        producer=asyncio.create_task(b.finish("done"))
        observer=asyncio.create_task(b.wait_finished())
        await asyncio.sleep(0)
        self.assertFalse(producer.done())
        await reader.aclose()
        for task in (producer,observer):
            with self.assertRaises(ReceiverAbandoned):
                await asyncio.wait_for(task,1)

    async def test_cancel_blocked_terminal_no_false_completion(self):
        b=CompletionMailbox(1)
        await b.publish("A")
        pending=asyncio.create_task(b.finish("failed"))
        await asyncio.sleep(0);pending.cancel()
        await asyncio.gather(pending,return_exceptions=True)
        observer=asyncio.create_task(b.wait_finished())
        await asyncio.sleep(0);self.assertFalse(observer.done())
        reader=b.receive()
        self.assertEqual(await anext(reader),("data","A"))
        await b.finish("cancelled")
        self.assertEqual(await observer,"cancelled")
        self.assertEqual([x async for x in reader],[("terminal","cancelled")])

    async def test_concurrent_producers_and_late_publish_refused(self):
        b=CompletionMailbox(1)
        await b.publish("A")
        pending=asyncio.create_task(b.publish("B"))
        await asyncio.sleep(0)
        with self.assertRaisesRegex(RuntimeError,"concurrent"):
            await b.publish("C")
        reader=b.receive()
        self.assertEqual(await anext(reader),("data","A"))
        await pending
        self.assertEqual(await anext(reader),("data","B"))
        await b.finish("done")
        with self.assertRaisesRegex(RuntimeError,"completed"):
            await b.finish("done")
        with self.assertRaisesRegex(RuntimeError,"completed"):
            await b.publish("late")
        self.assertEqual([x async for x in reader],[("terminal","done")])

    async def test_second_receiver_refused(self):
        b=CompletionMailbox(2)
        await b.publish("A")
        await b.finish("done")
        first=b.receive();second=b.receive()
        self.assertEqual(await anext(first),("data","A"))
        with self.assertRaisesRegex(RuntimeError,"one receiver"):
            await anext(second)
        self.assertEqual([x async for x in first],[("terminal","done")])

    async def test_receiver_cancellation_while_waiting_wakes_observer(self):
        b=CompletionMailbox(1)
        reader=b.receive()
        pending=asyncio.create_task(anext(reader))
        observer=asyncio.create_task(b.wait_finished())
        await asyncio.sleep(0)
        pending.cancel()
        await asyncio.gather(pending,return_exceptions=True)
        with self.assertRaises(ReceiverAbandoned):
            await asyncio.wait_for(observer,1)
        with self.assertRaises(ReceiverAbandoned):
            await b.publish("late")

    async def test_abandon_after_terminal_admission_does_not_change_outcome(self):
        b=CompletionMailbox(2)
        await b.publish("A")
        await b.finish("done")
        reader=b.receive()
        self.assertEqual(await anext(reader),("data","A"))
        await reader.aclose()
        self.assertEqual(await b.wait_finished(),"done")
