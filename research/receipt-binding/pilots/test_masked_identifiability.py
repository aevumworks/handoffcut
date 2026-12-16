"""Brute-force observable equivalence classes; development only."""
from collections import defaultdict
from itertools import product
import unittest

from blind_receipts import Receipt, project, score_full_history


def possible_decisions():
    possibilities = defaultdict(set)
    # Per effect: (routing class, true version, exposed version, repeat count).
    # A projection has at most three rows. Ground truth is computed from
    # effects before any receipts are assembled, independently of scoring.
    choices = [
        (role, version, exposed, repeats)
        for role, version, repeats in product(
            ("target", "other"), ("wanted", "different"), range(1, 4))
        for exposed in ("unknown", version)
    ]
    for count in range(4):
        for effects in product(choices, repeat=count):
            if sum(effect[3] for effect in effects) > 3:
                continue
            exact = (count == 1 and effects[0][:2] == ("target", "wanted"))
            rows = [
                Receipt("native", f"id{i}", role, exposed)
                for i, (role, _version, exposed, repeats) in enumerate(effects)
                for _ in range(repeats)
            ]
            for retained in (False, True):
                possibilities[project(rows, retain_identity=retained)].add(exact)
    return possibilities


class MaskedIdentifiability(unittest.TestCase):
    def test_score_matches_each_small_observable_equivalence_class(self):
        possibilities = possible_decisions()
        for bytes_, outcomes in possibilities.items():
            expected = {frozenset({True}): "yes", frozenset({False}): "no"}.get(
                frozenset(outcomes), "unknown"
            )
            with self.subTest(observation=bytes_):
                self.assertEqual(score_full_history(bytes_), expected)
