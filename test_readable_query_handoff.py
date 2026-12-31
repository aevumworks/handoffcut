import json
from pathlib import Path
import subprocess
import sys
import unittest


class ReadableQueryHandoff(unittest.TestCase):
    def test_complete_cli_chain(self):
        root = Path(__file__).resolve().parent / "examples"
        result = subprocess.run([sys.executable, "-S", "-B", str(root / "try-readable-query-handoff.py")],
                                capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), json.loads((root / "try-readable-query-handoff-observed.json").read_text()))
