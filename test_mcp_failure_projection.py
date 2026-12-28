import json
import unittest
from mcp_failure_projection import project


class ProjectionTests(unittest.TestCase):
    def test_never_formats_exception_messages_or_args(self):
        class Toxic(Exception):
            def __str__(self):
                raise AssertionError("must not format")
            def __repr__(self):
                raise AssertionError("must not format")
        e=Toxic("fictional-secret")
        e.__cause__=ValueError("fictional-other")
        e.__cause__.__context__=e
        r=project(ExceptionGroup("fictional-group",[e]),phase="call")
        self.assertEqual(r["categories"],["exception_group","other_error"])
        self.assertEqual(r["operation_state"],"uncertain")
        self.assertFalse(r["retry_authorized"])
        self.assertNotIn("fictional",json.dumps(r))

    def test_bounded_large_group_and_unknown_phase(self):
        r=project(ExceptionGroup("group",[ValueError(i) for i in range(100)]),phase="connect")
        self.assertTrue(r["truncated"])
        self.assertEqual(r["operation_state"],"not_assessed")
        with self.assertRaises(ValueError):
            project(ValueError(),phase="other")
