import unittest
from mcp_generation_fence import GenerationFence, Admission


class GenerationFenceTests(unittest.TestCase):
    def test_lost_then_fresh_generation(self):
        f=GenerationFence()
        self.assertEqual(f.connected(),1)
        old=f.admit("lost")
        f.disconnected()
        self.assertEqual(f.connected(),2)
        with self.assertRaises(ValueError):
            f.admit("lost")
        fresh=f.admit("new")
        self.assertFalse(f.returned(old))
        self.assertFalse(f.returned(Admission(2,"new")))
        self.assertTrue(f.returned(fresh))
        self.assertFalse(f.returned(fresh))
        self.assertEqual(f.receipt()["uncertain"],["lost"])
        self.assertEqual(f.receipt()["returned"],["new"])
        self.assertFalse(f.receipt()["retry_authorized"])

    def test_disconnect_all_pending_and_do_not_admit_while_down(self):
        f=GenerationFence()
        with self.assertRaises(ValueError):
            f.admit("early")
        f.connected()
        one=f.admit("one");two=f.admit("two")
        with self.assertRaises(ValueError):
            f.connected()
        self.assertTrue(f.returned(one))
        f.disconnected()
        self.assertFalse(f.returned(two))
        self.assertEqual(f.receipt()["uncertain"],["two"])
        with self.assertRaises(ValueError):
            f.admit("not-admitted")
