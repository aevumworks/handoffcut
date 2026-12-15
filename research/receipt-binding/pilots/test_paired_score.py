import unittest

from paired_score import compare, strict_dict


def key(c):
    return dict(case=c, view="latest", property="exactly_one")


def vote(c, v):
    return dict(key(c), status="ok", value=v)


class TestPairs(unittest.TestCase):
    def setUp(self):
        self.m = [key("a"), key("b")]
        self.l = [vote("a", "unknown"), vote("b", "yes")]
        self.r = [vote("a", "unknown"), vote("b", "no")]

    def test_valid_abstention_is_distinct_from_decision(self):
        s = compare(self.m, self.l, self.r)
        self.assertEqual((s["scheduled"], s["paired_valid"], s["both_unknown"]), (2, 2, 1))
        self.assertEqual((s["agreement"], s["decisive_agreement"], s["decisive_coverage"]), (.5, 0, .5))
        self.assertEqual(s["table"]["yes"]["no"], 1)

    def test_double_missing_does_not_manufacture_agreement(self):
        s = compare(self.m, self.l[1:], self.r[1:])
        self.assertEqual(s["paired_valid"], 1)
        self.assertEqual(s["both_unknown"], 0)
        self.assertEqual(s["left"]["missing"], 1)
        self.assertEqual(s["right"]["missing"], 1)

    def test_duplicates_invalidate_even_if_identical(self):
        for extra in (self.l[0], vote("a", "yes")):
            for rows in ([extra, *self.l], [*self.l, extra]):
                s = compare(self.m, rows, self.r)
                self.assertEqual((s["left"]["duplicate"], s["paired_valid"]), (1, 1))

    def test_invalid_and_timeout_are_not_abstentions(self):
        for invalid in (None, False, "", "UNKNOWN", [], {}):
            self.assertEqual(compare(self.m, self.l, [vote("a", invalid), self.r[1]])["right"]["malformed"], 1)
        timeout = dict(key("a"), status="timeout")
        for row, status in ((timeout, "timeout"), (dict(timeout, value="unknown"), "malformed")):
            result = compare(self.m, self.l, [row, self.r[1]])
            self.assertEqual(result["right"][status], 1)
            self.assertEqual(result["both_unknown"], 0)

    def test_unscheduled_results_do_not_expand_denominator(self):
        s = compare(self.m, [*self.l, vote("new", "no"), {}], self.r)
        self.assertEqual(s["scheduled"], 2)
        self.assertEqual(s["left_extra"], {"unscheduled": 1, "unkeyed": 1})

    def test_order_and_all_missing(self):
        self.assertEqual(compare(self.m, self.l, self.r), compare(self.m, self.l[::-1], self.r[::-1]))
        s = compare(self.m, [], [])
        self.assertIsNone(s["agreement"])
        self.assertIsNone(s["decisive_agreement"])
        self.assertEqual(s["decisive_coverage"], 0)

    def test_duplicate_manifest_and_json_members_are_rejected(self):
        with self.assertRaises(ValueError):
            compare([*self.m, self.m[0]], self.l, self.r)
        with self.assertRaises(ValueError):
            strict_dict([("value","yes"), ("value","unknown")])
