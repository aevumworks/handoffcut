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

    def test_pinned_bodyless_capture(self):
        import hashlib,json
        from smtp_envelope_receipt import expected_commands,review_capture
        plan={"sender":"a@example.invalid","recipients":["é@example.invalid"],"smtputf8":True,"server_supports":True}
        raw=json.dumps(plan).encode();pin=hashlib.sha256(raw).hexdigest()
        obs={"plan_sha256":pin,"commands_hex":[x.hex() for x in expected_commands(**plan)],"data_write_observed":True}
        enc=lambda obj:json.dumps(obj).encode()
        self.assertTrue(review_capture(raw,enc(obs),pin)["matched"])
        self.assertFalse(review_capture(raw,enc(obs|{"data_write_observed":False}),pin)["matched"])
        self.assertFalse(review_capture(raw,enc(obs|{"commands_hex":obs["commands_hex"][:-1]}),pin)["matched"])
        with self.assertRaises(ValueError):review_capture(raw,enc(obs),"0"*64)
        with self.assertRaises(ValueError):review_capture(raw,enc(obs|{"commands_hex":["ff FF"]}),pin)
