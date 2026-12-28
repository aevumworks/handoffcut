import json
import unittest

from filename_identity_receipt import encode_roster, verify_roster, token, display_name


class FilenameIdentityTests(unittest.TestCase):
    def test_byte_identity_and_mutations(self):
        names=[bytes([x])+b".pdf" for x in range(1,256) if x!=47]
        self.assertEqual(len(set(map(token,names))),len(names))
        colliding=[b"caf\xe9.pdf",b"caf\\udce9.pdf",b"plain.pdf"]
        self.assertEqual(display_name(colliding[0]),display_name(colliding[1]))
        raw=encode_roster(colliding)
        self.assertTrue(verify_roster(raw,colliding))
        self.assertFalse(verify_roster(raw,list(reversed(colliding))))
        self.assertFalse(verify_roster(raw,colliding[:-1]))
        for field,value in (("id_b64","wrong"),("display","other")):
            record=json.loads(raw);record["entries"][0][field]=value
            self.assertFalse(verify_roster(json.dumps(record),colliding))
        self.assertFalse(verify_roster(raw.replace('"format":','"format":"ignored","format":',1),colliding))
        self.assertFalse(verify_roster("\ud800",colliding))
        for value in (b"", b".", b"..", b"a/b", b"\0", b"x"*256):
            with self.assertRaises(ValueError):token(value)
        with self.assertRaises(ValueError):encode_roster([b"a",b"a"])
        with self.assertRaises(ValueError):encode_roster([b"x"]*129)
