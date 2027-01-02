import hashlib,tempfile,unittest
from pathlib import Path
from ini_interpolation_review import review,main
class IniTest(unittest.TestCase):
 def test_actual_basic_file(self):
  raw=b"[DEFAULT]\nbase=ok\n[s]\n%%=value\nref=%(%%)s\nwrong=%(base)s%bad\nmissing=%(absent)s\n"
  report=review(raw,"basic")
  rows={(r["section"],r["option"]):r for r in report["options"]}
  self.assertEqual(rows["s","ref"]["kind"],"ok")
  self.assertEqual(rows["s","wrong"]["position"],8)
  self.assertEqual(rows["s","missing"]["error"],"InterpolationMissingOptionError")
  self.assertEqual(rows["s","base"]["kind"],"ok")
 def test_extended(self):
  raw=b"[a]\n$$=ok\n[b]\nref=${a:$$}\ncycle=${cycle}\nwrong=${a:$$}$bad\n"
  rows={(r["section"],r["option"]):r for r in review(raw,"extended")["options"]}
  self.assertEqual(rows["b","ref"]["kind"],"ok")
  self.assertEqual(rows["b","cycle"]["error"],"InterpolationDepthError")
  self.assertEqual(rows["b","wrong"]["position"],7)
 def test_cli_pin(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"x.ini"; raw=b"[s]\nx=%bad\n";p.write_bytes(raw)
   args=[str(p),"--mode","basic","--source-sha256"]
   self.assertEqual(main(args+[hashlib.sha256(raw).hexdigest()]),1)
   self.assertEqual(main(args+["0"*64]),2)
   self.assertEqual(p.read_bytes(),raw)
