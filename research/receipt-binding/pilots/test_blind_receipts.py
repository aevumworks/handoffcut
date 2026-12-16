from itertools import permutations
import json
import unittest

from blind_receipts import Receipt, project


def target(authority, ident):
    return Receipt(authority, ident, "target","wanted")


class BlindProjectionTest(unittest.TestCase):
    def test_masked_row_multiplicity_not_distinct_effect_count(self):
        a,b = target("thread","private_a"),target("thread","private_b")
        collision = project([a,a],retain_identity=False)
        self.assertEqual(collision,project([a,b],retain_identity=False))
        self.assertEqual(json.loads(collision),[["target","wanted"],["target","wanted"]])
        self.assertNotEqual(project([a,a],retain_identity=True),project([a,b],retain_identity=True))
        self.assertNotEqual(collision,project([a],retain_identity=False))

    def test_namespace_prevents_unqualified_id_collision(self):
        a,b = target("alpha","same"),target("beta","same")
        self.assertNotEqual(project([a,a],retain_identity=True),project([a,b],retain_identity=True))

    def test_both_arms_order_rename_and_tied_groups_invariant(self):
        a,b,c=target("workspace_a","1"),target("workspace_a","2"),Receipt("workspace_b","2","other","different")
        a2,b2,c2=target("another_namespace","second"),target("another_namespace","first"),Receipt("anonymous","one","other","different")
        for arm in (True,False):
            expected = project([a,a,b,c],retain_identity=arm)
            for candidate in permutations([a2,a2,b2,c2]):
                self.assertEqual(project(candidate,retain_identity=arm),expected)
            self.assertNotIn(b"workspace",expected)
            self.assertNotIn(b"another_namespace",expected)

    def test_projection_preserves_relevant_public_semantics(self):
        x=target("alice","42")
        self.assertNotEqual(project([x],retain_identity=False),project(
            [Receipt("alice","42","other","wanted")],retain_identity=False))
        self.assertNotEqual(project([x],retain_identity=False),project(
            [Receipt("alice","42","target","different")],retain_identity=False))

    def test_conflicting_identity_and_arbitrary_extra_metadata_rejected(self):
        x=target("alice","id")
        with self.assertRaises(ValueError):
            project([x,Receipt("alice","id","target","different")],retain_identity=False)
        with self.assertRaises(ValueError):
            project([{"authority":"alice","id":"id","role":"target","version":"wanted",
                      "replay":True}],retain_identity=False)
