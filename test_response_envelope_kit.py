import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parent


class EnvelopeKit(unittest.TestCase):
    def test_fixed_download_and_changed_fixture(self):
        archive=ROOT/"response-envelope-kit.zip"
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
                         "9d47fdb384b1d32a38b3e3ca737a6ce1ca6a1c8810e3c8bd3bb651a7f5cd3333")
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(archive) as z:
            d=Path(directory)
            for name in ("response_envelope_receipt.py","response_envelope_gate.py","response_envelope_demo.py"):
                self.assertEqual(z.read(name),(ROOT/name).read_bytes())
            z.extractall(d)
            before={p.name:p.read_bytes() for p in d.iterdir()}
            pin=hashlib.sha256(before["manifest.json"]).hexdigest()
            cmd=[sys.executable,"-S","-B",str(d/"response_envelope_demo.py"),"--manifest-sha256",pin]
            ok=subprocess.run(cmd,cwd=d,capture_output=True)
            self.assertEqual(ok.returncode,0,ok.stderr)
            self.assertEqual({p.name:p.read_bytes() for p in d.iterdir()},before)
            (d/"responses-whitespace.body").write_bytes(b"{}")
            self.assertEqual(subprocess.run(cmd,cwd=d,capture_output=True).returncode,2)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],cwd=d,capture_output=True).returncode,2)
