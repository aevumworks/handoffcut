import unittest

from clock_witness import Sample as S, bracket


class TestIntervals(unittest.TestCase):
    def test_early_and_inclusive_upper_endpoint(self):
        self.assertEqual(bracket([S(5,7,False),S(29,30,True)],30),(5,30,"visible_by_cutoff"))

    def test_late_endpoint_is_strict(self):
        self.assertEqual(bracket([S(31,34,False),S(36,39,True)],30),(31,39,"visible_after_cutoff"))
        self.assertEqual(bracket([S(30,34,False),S(36,39,True)],30)[-1],"boundary_unresolved")

    def test_straddle_with_absence_and_presence_both_observed(self):
        self.assertEqual(bracket([S(26,27,False),S(34,36,True)],30),(26,36,"boundary_unresolved"))

    def test_no_presence_not_proof_of_no_commit(self):
        self.assertEqual(bracket([S(25,26,False),S(32,33,False)],30),(32,None,"unobserved"))

    def test_snapshot_uses_start_of_absence_and_end_of_presence(self):
        self.assertEqual(bracket([S(20,31,False),S(31,34,True)],30),(20,34,"boundary_unresolved"))

    def test_nonmonotonic_reads_and_disappearing_effect_fail(self):
        for rows in ([S(20,22,False),S(21,23,True)],[S(20,21,True),S(25,26,False)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                bracket(rows,30)
