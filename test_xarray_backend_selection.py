from types import SimpleNamespace
import unittest
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xarray_backend_selection import review

def ep(name="fixture",distribution="fixture-package",target="fixture:Backend"):
    return SimpleNamespace(name=name,dist=SimpleNamespace(name=distribution),value=target,
                           load=lambda: (_ for _ in ()).throw(AssertionError("load called")))


class SelectionTest(unittest.TestCase):
    def test_metadata_only(self):
        args=("fixture","fixture-package","fixture:Backend")
        self.assertTrue(review(*args,entries=[ep(),ep(name="other")])["matched"])
        for entries in ([],[ep(),ep()],[ep(target="other:Backend")],[ep(distribution="another")]):
            self.assertFalse(review(*args,entries=entries)["matched"])
    def test_actual_metadata_cli_does_not_import(self):
        with TemporaryDirectory() as td:
            root=Path(td); d=root/"fixturepackage-1.0.dist-info";d.mkdir()
            (d/"METADATA").write_text("Metadata-Version: 2.3\nName: fixturepackage\nVersion: 1.0\n")
            (d/"entry_points.txt").write_text("[xarray.backends]\nfixturetest = fixturetest:Backend\n")
            (root/"fixturetest.py").write_text("raise AssertionError('metadata tool imported a plugin')\n")
            env=os.environ.copy();env["PYTHONPATH"]=str(root)
            base=[sys.executable,"-S","-B","xarray_backend_selection.py","fixturetest",
                  "--distribution","fixturepackage","--target"]
            for target,code in [("fixturetest:Backend",0),("wrong:Backend",1)]:
                r=subprocess.run(base+[target],env=env,capture_output=True,text=True,timeout=10)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertFalse(json.loads(r.stdout)["plugins_loaded"])
    def test_reject_empty(self):
        with self.assertRaises(ValueError):review("","pkg","module:Class",entries=[])
