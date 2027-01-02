import configparser
import unittest
from interpolation_scan import scan,checked,BasicChecked,ExtendedChecked

class InterpolationTest(unittest.TestCase):
    def test_original_offsets(self):
        for mode,value,pos in (("basic","前%%-%(a)s%bad",9),("extended","前$$-${a}$bad",8),("basic","%(%%)s%bad",6),("extended","${$$}$bad",5)):
            self.assertEqual(scan(value,mode),pos)
    def test_marker_inside_reference(self):
        for mode,value in (("basic","%(%%)s"),("extended","${$$}"),("extended","${other:$$}")):
            self.assertEqual(checked(value,mode),value)
    def test_assignment_and_lookup_distinct(self):
        for cls,key,ref in ((BasicChecked,"%%","%(%%)s"),(ExtendedChecked,"$$","${$$}")):
            cp=configparser.ConfigParser(interpolation=cls())
            cp.add_section("s");cp.set("s",key,"ok")
            cp.set("s","ref",ref)
            self.assertEqual(cp.get("s","ref"),"ok")
            self.assertEqual(cp.get("s","ref",raw=True),ref)
            with self.assertRaises(ValueError):cp.set("s","ref",ref+"%bad" if key=="%%" else ref+"$bad")
            self.assertEqual(cp.get("s","ref"),"ok")
            missing="%(absent)s" if key=="%%" else "${absent}"
            cp.set("s","missing",missing)
            with self.assertRaises(configparser.InterpolationMissingOptionError):cp.get("s","missing")
    def test_unsupported_mode(self):
        for mode in ("none",[]):
            with self.assertRaises(ValueError):scan("abc",mode)
