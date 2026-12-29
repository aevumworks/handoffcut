import hashlib
from types import SimpleNamespace as Obj
import unittest
from final_phase_receipt import select_final

FORMAT={"type":"json_schema","name":"Record","schema":{"type":"object"}}


def message(id="final",phase="final_answer",status="completed",raw='{"value":3}',parsed=None):
    if parsed is None:
        parsed=Obj(model_dump=lambda **kwargs:{"value":3})
    return Obj(type="message",id=id,phase=phase,status=status,role="assistant",
               content=[Obj(type="output_text",text=raw,parsed=parsed)])


class FinalPhaseTest(unittest.TestCase):
    def test_exact_owner_and_digest(self):
        r=Obj(id="response",status="completed",output=[message("draft","commentary"),message()])
        result=select_final(r,FORMAT,FORMAT)
        self.assertEqual(result,{"response_id":"response","message_id":"final",
            "text_sha256":hashlib.sha256(b'{"value":3}').hexdigest(),"parsed":{"value":3}})

    def test_refuse_ambiguous(self):
        for items in ([message("x","commentary")],[message(),message("second")],
                      [message("final","commentary"),message()],
                      [message("x",None)], [message(status="incomplete")],
                      [message(raw='{"value":4}')], [message(raw='{"value":3.0000000000000001}')]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                select_final(Obj(id="r",status="completed",output=items),FORMAT,FORMAT)

    def test_refuse_wrong_wire_or_uncompleted(self):
        r=Obj(id="r",status="completed",output=[message()])
        with self.assertRaises(ValueError):
            select_final(r,FORMAT,{"type":"text"})
        r.status="incomplete"
        with self.assertRaises(ValueError):
            select_final(r,FORMAT,FORMAT)
