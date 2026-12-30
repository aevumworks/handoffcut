import unittest
from generic_handoff_receipt import assess,approved_projection
class GenericHandoffTest(unittest.TestCase):
    def test_separate_stages(self):
        e={"value":1,"label":"one"}
        self.assertEqual(assess(e,e,{"value":1},True),{"runtime_preserved":True,"wire_preserved":False,"same_instance":True})
        self.assertFalse(assess(e,{"value":True,"label":"one"},e,False)["runtime_preserved"])
        self.assertFalse(assess(e,None,None,False)["wire_preserved"])
    def test_projection(self):
        self.assertEqual(approved_projection({"value":1,"label":"one","private":"unapproved"},["value","label"]),{"value":1,"label":"one"})
        with self.assertRaises(ValueError):approved_projection({"value":1},["value","label"])
        with self.assertRaises(ValueError):approved_projection({"value":1},["value","value"])
