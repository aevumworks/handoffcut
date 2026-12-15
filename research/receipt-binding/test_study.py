"""Contract, negative control and adversarial metamorphic checks. Offline."""
import itertools
import unittest

import study as s


def view(*rows, **override):
    return s.View("done", False, False, True, rows)._replace(**override)


OK = s.Entry("now", "thread", "v2", "settled", "a")


class Contract(unittest.TestCase):
    def test_named_examples(self):
        examples = [
            (s.YES, view(OK, status="waiting")),
            (s.YES, view(OK, status="error")),
            (s.NO, view(OK._replace(stage="queued"))),
            (s.NO, view(OK._replace(run="prior"))),
            (s.NO, view(OK._replace(destination="parent"))),
            (s.NO, view(OK._replace(version="v1"))),
            (s.NO, view(OK, OK._replace(receipt="b", version="v1"))),
            (s.NO, view(silence_allowed=True)),
            (s.NO, view(suppression_recorded=True)),
            (s.QUIET, view(silence_allowed=True, suppression_recorded=True)),
            (s.UNKNOWN, view(certified_complete=False)),
            (s.UNKNOWN, view(OK, certified_complete=False)),
            (s.NO, view(OK._replace(destination="parent"), certified_complete=False)),
        ]
        for expected, observation in examples:
            with self.subTest(observation=observation):
                self.assertEqual(s.evidence(observation), expected)

    def test_receipt_collision(self):
        once, twice = view(OK, OK), view(OK, OK._replace(receipt="b"))
        self.assertEqual(s.evidence(once), s.YES)
        self.assertEqual(s.evidence(twice), s.NO)
        self.assertEqual(s.erase(once, "receipt"), s.erase(twice, "receipt"))
        self.assertEqual(s.evidence(s.erase(once, "receipt")), s.UNKNOWN)
        self.assertTrue(s.predictions(twice)["exists_exact"])

    def test_extension_beyond_two_slots(self):
        logs = [OK] * 4 + [OK._replace(receipt="z", run="prior")] * 2
        self.assertEqual(s.evidence(view(*logs)), s.YES)
        self.assertEqual(s.evidence(view(*logs, OK._replace(receipt="c"))), s.NO)

    def test_partial_ledger_safety_every_subset_and_reverse(self):
        for w in s.worlds():
            v = w.observe()
            for k in range(len(v.records) + 1):
                for kept in itertools.combinations(v.records, k):
                    for records in (kept, kept[::-1]):
                        seen = v._replace(certified_complete=False, records=records)
                        self.assertIn(s.evidence(seen), (w.truth(), s.UNKNOWN))

    def test_violate_identity_assumption(self):
        # A provider reusing a job ID for two effects defeats the rule.
        true_twice = (OK, OK._replace(receipt="b"))
        aliased = view(*(row._replace(receipt="job") for row in true_twice))
        self.assertEqual(s.evidence(aliased), s.YES)  # false close by construction

    def test_violate_completeness_assumption(self):
        # A mislabeled truncated export hides the second effect.
        ledger = (OK, OK._replace(receipt="b"))
        self.assertEqual(s.evidence(view(*ledger)), s.NO)
        self.assertEqual(s.evidence(view(*ledger[:1])), s.YES)  # false close


class Enumeration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arms, cls.witnesses, cls.goals = s.study()

    def test_scope_and_bound(self):
        full = self.arms["complete"]
        self.assertEqual(full["views"], 3 * 2 * 2 * (1 + 16 + 16 + 16**2))
        self.assertEqual(full["signatures"], full["views"])
        self.assertEqual(full["scores"]["exists_exact"]["false_close"], 84)
        self.assertEqual(self.arms["without_status"]["ambiguous_signatures"], 0)
        self.assertEqual(self.arms["status_only"]["ambiguous_signatures"], 3)
        self.assertEqual(self.arms["without_receipt"]["minimum_forced_errors"], 12)
        self.assertEqual(self.goals["at_least_one_match"]["ambiguous_signatures_without_receipt"], 0)

    def test_all_ablations_supply_real_witness_pairs(self):
        for k in ("run", "destination", "version", "stage", "receipt",
                  "silence_allowed", "suppression_recorded"):
            w = self.witnesses["without_" + k]
            labels = []
            for side in w["worlds_before_projection"]:
                d = dict(side["full_view"])
                d["records"] = tuple(s.Entry(**r) for r in d["records"])
                v = s.View(**d)
                self.assertEqual(s.as_dict(s.erase(v, k)), w["seen_by_both"])
                labels.append(side["oracle"] in s.CLOSED)
            self.assertEqual(labels, [False, True])


if __name__ == "__main__":
    unittest.main()
