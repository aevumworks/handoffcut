import unittest
from tls_setup_receipt import review
GOOD={"kind":"connected","verified_tls":True,"hostname_check":True}
LOAD={"kind":"trust_load","operation":"default_certs","on_event_loop":False}
class TLSSetupTests(unittest.TestCase):
    def test_verified_connection(self):
        self.assertTrue(review([LOAD,GOOD],1)["matched"])
        self.assertTrue(review([GOOD],1)["matched"])
    def test_default_loop_and_missing_connection(self):
        self.assertFalse(review([{**LOAD,"on_event_loop":True},GOOD],1)["matched"])
        self.assertFalse(review([LOAD],1)["matched"])
    def test_verification_is_not_optional(self):
        self.assertFalse(review([{**GOOD,"hostname_check":False}],1)["matched"])
        self.assertFalse(review([{**GOOD,"verified_tls":False}],1)["matched"])
        with self.assertRaises(ValueError): review([{**LOAD,"on_event_loop":0}],1)
