import unittest
from copy import deepcopy
from tool_part_attach import attach
from tool_part_owner_receipt import review

PLAN={"response_ids":["chart","artifact"],"texts":["chart text","second"]}
def baseline():
    return [{"role":"user","parts":[{"function_response":{"id":"chart"}},{"function_response":{"id":"artifact"}}]},
            {"role":"user","parts":[{"text":"artifact body"}]}]

class AttachTest(unittest.TestCase):
    def test_exact_current_group(self):
        raw=baseline();saved=deepcopy(raw)
        result=attach(PLAN,raw)
        self.assertEqual(raw,saved)
        self.assertEqual(result[1],raw[1])
        self.assertTrue(review(PLAN,result)["matched"])
        self.assertEqual(attach(PLAN,result),result)
    def test_refusal(self):
        for variant in ("wrong","partial","duplicate","extra response"):
            raw=baseline()
            if variant=="wrong":raw[1]["parts"].append({"text":"chart text"})
            elif variant=="partial":raw[0]["parts"].append({"text":"chart text"})
            elif variant=="duplicate":raw.append(deepcopy(raw[0]))
            else:raw[0]["parts"].append({"function_response":{"id":"extra"}})
            saved=deepcopy(raw)
            with self.assertRaises(ValueError):attach(PLAN,raw)
            self.assertEqual(raw,saved)
