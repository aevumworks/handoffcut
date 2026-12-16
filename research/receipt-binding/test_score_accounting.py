from fractions import Fraction
from itertools import product
import unittest

from score_accounting import account


def row(i, truth, prediction, certified=True, receiver="A"):
    return dict(id=str(i), receiver=receiver, certified=certified,
                truth=truth, prediction=prediction)


class AccountingTest(unittest.TestCase):
    def test_swapped_close_types_are_not_binary_errors(self):
        data = [row(1, "delivered", "intentional_silence"),
                row(2, "intentional_silence", "delivered"),
                row(3, "unmet", "unmet")]
        r = account(data)["A"]
        self.assertEqual(r["known_binary_false_closures"], 0)
        self.assertEqual(r["known_wrong_close_type"], 2)
        self.assertEqual(r["possible_semantic_false_closures"], [2, 2])

    def test_conditioned_and_all_positives_not_pooled(self):
        a = [row(i, "delivered", "delivered" if i < 5 else "unknown", i < 5)
             for i in range(20)]
        b = [row(i, "delivered", "delivered" if i < 12 else "unknown", i < 16, "B")
             for i in range(20)]
        r = account(a + b)
        self.assertEqual(r["A"]["certified_known_confirmation_fraction"], "1")
        self.assertEqual(r["A"]["known_confirmation_fraction"], "1/4")
        self.assertEqual(r["B"]["certified_known_confirmation_fraction"], "3/4")
        self.assertEqual(r["B"]["known_confirmation_fraction"], "3/5")

    def test_unknown_confirmations_can_change_the_outcome(self):
        for n in range(5):
            for predicted in product(("unknown", "delivered"), repeat=n):
                for known in ("unknown", "delivered", "unmet"):
                    data = [row(i, "unknown", p) for i, p in enumerate(predicted)]
                    data += [row(n, known, "delivered")]
                    r = account(data)["A"]
                    choices = [("delivered", "unmet") if x["truth"] == "unknown"
                               else (x["truth"],) for x in data]
                    fractions = []
                    for truth in product(*choices):
                        p = truth.count("delivered")
                        c = sum(t == "delivered" and x["prediction"] == "delivered"
                                for t, x in zip(truth, data))
                        if p:
                            fractions.append(Fraction(c, p))
                    self.assertEqual(r["possible_confirmation_fraction_if_defined"],
                                     [str(min(fractions)), str(max(fractions))]
                                     if fractions else [None, None])

    def test_reject_duplicate_missing_or_malformed(self):
        good = row(0, "unmet", "unknown", False)
        for data in ([], [good, good], [dict(good, certified=1)],
                     [dict(good, truth=None)], [dict(good, note="leaks scenario")]):
            with self.assertRaises(ValueError):
                account(data)

    def test_unknown_certified_truths_change_the_apparent_threshold(self):
        data = [row(0, "delivered", "delivered"),
                row(1, "unknown", "unknown"), row(2, "unknown", "unknown"),
                row(3, "unknown", "delivered"),
                row(4, "delivered", "unknown", False)]
        scored = account(data)["A"]
        self.assertEqual(scored["certified_known_confirmation_fraction"], "1")
        self.assertEqual(scored["possible_certified_confirmation_fraction_if_defined"],
                         ["1/3", "1"])
        self.assertFalse(scored["certified_confirmation_fraction_can_be_undefined"])
        self.assertEqual(scored["possible_confirmation_fraction_if_defined"],
                         ["1/4", "2/3"])
        self.assertEqual(scored["possible_semantic_false_closures"], [0, 1])

    def test_no_certified_positives_is_not_zero_coverage(self):
        scored = account([row(0, "delivered", "delivered", False)])["A"]
        self.assertIsNone(scored["certified_known_confirmation_fraction"])
        self.assertEqual(scored["possible_certified_confirmation_fraction_if_defined"],
                         [None, None])
        self.assertTrue(scored["certified_confirmation_fraction_can_be_undefined"])
