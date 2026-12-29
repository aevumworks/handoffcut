import unittest
from tool_text_encoding_receipt import inspect_output, review


class ToolTextEncodingTests(unittest.TestCase):
    def test_unicode_scalar_is_not_surrogate_code_units(self):
        scalar="A🐋B"
        pair="A"+chr(0xd83d)+chr(0xdc0b)+"B"
        self.assertTrue(inspect_output(scalar)["sendable_utf8"])
        self.assertEqual(inspect_output(pair)["first_surrogate_offsets"],[1,2])
        self.assertFalse(review("x",pair,"x",scalar)["matched"])
        self.assertFalse(inspect_output(chr(0xd800))["sendable_utf8"])
        self.assertFalse(inspect_output(chr(0xdfff))["sendable_utf8"])

    def test_literal_escape_is_not_original_invalid_text(self):
        invalid="A"+chr(0xd83d)+"B"
        literal=r"A\ud83dB"
        self.assertTrue(inspect_output(literal)["sendable_utf8"])
        self.assertFalse(review("x",invalid,"x",literal)["matched"])
        self.assertTrue(review("x",literal,"x",literal)["matched"])

    def test_no_normalization_or_cross_call_substitution(self):
        self.assertFalse(review("x","é","x","e\u0301")["matched"])
        self.assertFalse(review("x","测试","y","测试")["matched"])
        self.assertTrue(review("x","测试","x","测试")["matched"])
        with self.assertRaises(ValueError):
            inspect_output({"text":"fixture"})
