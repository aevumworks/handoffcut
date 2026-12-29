import unittest
from fresh_format_args import build
class Model:pass
class FormatArgsTests(unittest.TestCase):
    def test_explicit_choice(self):
        self.assertEqual(build(model="fixture",input_text="input",output_model=None)["text"],{"format":{"type":"text"}})
        args=build(model="fixture",input_text="input",output_model=Model)
        self.assertIs(args["text_format"],Model);self.assertNotIn("text",args)
        self.assertNotIn("parse_as",args)
    def test_refuse_format_history_and_other_opaque_overlays(self):
        for k in ("text","input","previous_response_id","conversation","prompt","response_id","tools","stream","model"):
            with self.assertRaises(ValueError):
                build(model="fixture",input_text="input",output_model=Model,extra_body={k:None})
    def test_copy_and_strict_json(self):
        extra={"metadata":{"label":"approved"}}
        args=build(model="fixture",input_text="input",output_model=Model,extra_body=extra)
        args["extra_body"]["metadata"]["label"]="changed"
        self.assertEqual(extra["metadata"]["label"],"approved")
        for extra in ([],{"store":float("nan")},{"metadata":{1:"x"}}):
            with self.assertRaises(ValueError):build(model="fixture",input_text="input",output_model=Model,extra_body=extra)
    def test_no_conversation_input_or_implicit_parser(self):
        with self.assertRaises(ValueError):build(model="fixture",input_text=[],output_model=Model)
        with self.assertRaises(ValueError):build(model="fixture",input_text="input",output_model="Model")
if __name__=="__main__":unittest.main()
