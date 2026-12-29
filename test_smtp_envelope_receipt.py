import unittest
from smtp_envelope_receipt import preflight,review
class TestEnvelope(unittest.TestCase):
    def test_option_and_exact_commands(self):
        sender="a@example.invalid";r=["é@example.invalid"]
        self.assertEqual(preflight(sender,r,True,True),("SMTPUTF8",))
        with self.assertRaises(ValueError):preflight(sender,r,False,True)
        with self.assertRaises(ValueError):preflight(sender,r,True,False)
        wire=[b"mail FROM:<a@example.invalid> SMTPUTF8\r\n","rcpt TO:<é@example.invalid>\r\n".encode(),b"data\r\n",b"test\r\n.\r\n"]
        self.assertTrue(review(sender,r,True,True,wire))
        self.assertFalse(review(sender,r,True,True,wire[:1]+[b"rcpt TO:<b@example.invalid>\r\n"]+wire[2:]))
        for address in ("x\r\n@example.invalid","x@y,z","x@é.invalid"):
            with self.assertRaises(ValueError):preflight(sender,[address],True,True)
