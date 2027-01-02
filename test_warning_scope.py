"""Native warning-context controls: failures must not corrupt outer scopes."""
import unittest
import warnings

from warning_scope import configured_warnings


class WarningScopeTests(unittest.TestCase):
    def test_setup_failure_restores_outer_scope(self):
        invalid = [{"action": "bogus"}, {"action": "always", "lineno": "not-line"},
                   {"action": "always", "lineno": -1}]
        for record in (False, True):
            for kwargs in invalid:
                with self.subTest(record=record, kwargs=kwargs):
                    with warnings.catch_warnings(record=True) as outer:
                        warnings.simplefilter("always")
                        before = warnings.filters
                        entered = False
                        with self.assertRaises((AssertionError, ValueError, TypeError)):
                            with configured_warnings(record=record, **kwargs):
                                entered = True
                        self.assertFalse(entered)
                        self.assertIs(warnings.filters, before)
                        warnings.warn("outer sentinel")
                        self.assertEqual([str(x.message) for x in outer],
                                         ["outer sentinel"])

    def test_success_and_body_failure(self):
        for record in (False, True):
            for append in (False, True):
                for fail in (False, True):
                    with self.subTest(record=record, append=append, fail=fail):
                        with warnings.catch_warnings(record=True) as outer:
                            warnings.simplefilter("always")
                            before = warnings.filters
                            try:
                                with configured_warnings(record=record, action="always",
                                                         append=append) as inner:
                                    warnings.warn("inner")
                                    if record:
                                        self.assertEqual([str(x.message) for x in inner], ["inner"])
                                    else:
                                        self.assertIsNone(inner)
                                    if fail:
                                        raise RuntimeError("body failure")
                            except RuntimeError:
                                self.assertTrue(fail)
                            self.assertIs(warnings.filters, before)
                            warnings.warn("outer")
                            self.assertEqual([str(x.message) for x in outer],
                                             ["outer"] if record else ["inner", "outer"])

    def test_append_precedence(self):
        for append in (False, True):
            with self.subTest(append=append), warnings.catch_warnings(record=True):
                warnings.simplefilter("ignore")
                with configured_warnings(record=True, action="always", append=append) as inner:
                    warnings.warn("precedence")
                self.assertEqual(len(inner), 0 if append else 1)

    def test_native_error_type(self):
        # Probe simplefilter within an already-entered scope; its native
        # exception on 3.12 differs from 3.13. Do not normalize it.
        for kwargs in ({"action": "bogus"}, {"action": "always", "lineno": -1},
                       {"action": "always", "lineno": "not-line"}):
            with warnings.catch_warnings():
                with self.assertRaises(Exception) as native:
                    warnings.simplefilter(**kwargs)
            entered = False
            with self.assertRaises(type(native.exception)):
                with configured_warnings(**kwargs):
                    entered = True
            self.assertFalse(entered)


if __name__ == "__main__":
    unittest.main()
