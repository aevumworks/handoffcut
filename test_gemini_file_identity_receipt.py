import unittest
from gemini_file_identity_receipt import check, approved_resource

class FileIdentityTests(unittest.TestCase):
    def test_canonical_boundaries_and_independent_failures(self):
        for slug in ("a","123-456","a"*40,"a--z"):
            name="files/"+slug
            self.assertEqual(approved_resource(name),name)
            self.assertTrue(check(name,"GET","/v1beta/"+name,name)["matched"])
        for name in ("files/","files/-a","files/a-","files/A","files/"+("a"*41),"a","files/a/b"):
            with self.assertRaises(ValueError):approved_resource(name)
        for path,returned,r,s in (("/v1beta/files/123","files/123",False,False),
                                   ("/v1beta/files/123-456","files/123",True,False),
                                   ("/v1beta/files/123","files/123-456",False,True)):
            self.assertEqual(check("files/123-456","GET",path,returned),
                             {"request_route_matches":r,"returned_identity_matches":s,"matched":False})
        self.assertFalse(check("files/a","POST","/v1beta/files/a","files/a")["matched"])
        self.assertFalse(check("files/a","GET","/v1beta/files/a",None)["matched"])
