import unittest
from redirect_scope_receipt import admitted,https_origin
A="https://owned.example.invalid"
class ScopeTest(unittest.TestCase):
    def test_exact_origin(self):
        for url in (A+"/x",A+":443/path","https://OWNED.example.invalid/path"):
            self.assertTrue(admitted(url,A))
    def test_refuse(self):
        for url in ("https://other.example.invalid/path",A+":444/path","http://owned.example.invalid/path","https://owned.example.invalid.other.invalid/path","https://user@owned.example.invalid/path","https://owned.example.invalid./path","https://owned.example.invalid:bad/path",A+"/x#fragment","https://owned.example.invalid\\path"):
            self.assertFalse(admitted(url,A))
        with self.assertRaises(ValueError):admitted(A,A+"/path")
