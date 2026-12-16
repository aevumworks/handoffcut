from itertools import product
import unittest

from masking_order import project, report
from study import Entry, View


class MaskingOrderTest(unittest.TestCase):
    def test_change_only_hidden_value(self):
        rows = (Entry("now", "thread", "v2", "settled", "a"),
                Entry("prior", "thread", "v2", "queued", "b"))
        v = View("done", False, False, True, rows)
        v2 = v._replace(records=(rows[0]._replace(run="prior"), rows[1]))
        self.assertEqual(project(v, "run", "fixed"), project(v2, "run", "fixed"))
        self.assertEqual(project(v, "run", "visible"), project(v2, "run", "visible"))
        self.assertNotEqual(project(v, "run", "full-then-mask"),
                            project(v2, "run", "full-then-mask"))

    def test_reproduce_five_mask_controls(self):
        result = report()
        self.assertEqual(result["synthetic_views"], 3468)
        expected = dict(run=(462, 237), destination=(312, 264),
                        version=(312, 288), stage=(462, 453), receipt=(12, 12))
        for fld, (safe, leaky) in expected.items():
            scores = result["masks"][fld]
            self.assertEqual(scores["fixed"]["forced_errors"], safe)
            self.assertEqual(scores["visible"]["forced_errors"], safe)
            self.assertEqual(scores["full-then-mask"]["forced_errors"], leaky)

    def test_hidden_value_metamorphic_pairs(self):
        axes = [("now", "prior"), ("parent", "thread"), ("v1", "v2"),
                ("queued", "settled")]
        changing = tuple(product(*axes))
        for field, values, expected in zip(Entry._fields, axes, (128, 64, 32, 16)):
            checked = failed_control = 0
            for left, right in product(changing, repeat=2):
                rows = (Entry(*left, "a"), Entry(*right, "b"))
                view = View("done", False, False, True, rows)
                for idx, row in enumerate(rows):
                    if getattr(row, field) != values[0]:
                        continue
                    seq = list(rows)
                    seq[idx] = row._replace(**{field: values[1]})
                    other = view._replace(records=tuple(seq))
                    checked += 1
                    for mode in ("fixed", "visible"):
                        self.assertEqual(project(view, field, mode),
                                         project(other, field, mode))
                    failed_control += project(view, field, "full-then-mask") != project(
                        other, field, "full-then-mask")
            self.assertEqual(checked, 256)
            self.assertEqual(failed_control, expected)
