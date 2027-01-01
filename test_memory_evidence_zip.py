import hashlib,io,json,subprocess,tempfile,unittest,zipfile
from pathlib import Path
from build_memory_evidence_zip import build,FILES,ROOT

class TestMemoryEvidenceZip(unittest.TestCase):
    def test_archive_exact(self):
        data=(ROOT/"examples/memory-evidence-kit/memory-evidence.zip").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),"720ad25ac60751af61cba5e670608613a9b5fa0439ab556211e3a9fd200ab0f8")
        self.assertEqual(data,build())
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.namelist(),sorted(FILES))
            for name in FILES:self.assertEqual(z.read(name),(ROOT/name).read_bytes())
