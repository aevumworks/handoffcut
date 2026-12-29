import hashlib
import json
import unittest

from wire_logprob_receipt import review


def chunk(choices, ident="fixture", **kwargs):
    return ("data: " + json.dumps({"object":"chat.completion.chunk","id":ident,"choices":choices,**kwargs})+"\n\n").encode()


def choice(index, token=None, stop=False):
    return {"index":index,"delta":{"content":token} if token is not None else {},
            "finish_reason":"stop" if stop else None,
            "logprobs":{"content":[{"token":token,"bytes":list(token.encode()),"logprob":-0.5,"top_logprobs":[]}]} if token is not None else None}


def projection(tokens):
    return json.dumps({"choices":[{"index":i,"content":[{"token":t,"bytes":list(t.encode()),"logprob":-0.5} for t in seq],"refusal":[]} for i,seq in enumerate(tokens)]}).encode()


FIRST = chunk([choice(0,"中")])
NEXT = chunk([choice(1,"A")])
REPEAT = chunk([choice(1,"A")])
STOP = chunk([choice(0,stop=True),choice(1,stop=True)])
DONE = b"data: [DONE]\n\n"
WIRE = FIRST+NEXT+REPEAT+STOP+DONE
FINAL = projection([["中"],["A","A"]])


class WireLogprobTests(unittest.TestCase):
    def verify(self, wire=WIRE, final=FINAL):
        return review(wire,final,2,hashlib.sha256(wire).hexdigest())

    def test_exact_repetitions_and_score_order(self):
        self.assertTrue(self.verify()["matches"])
        self.assertFalse(self.verify(final=projection([["中"],["A"]]))["matches"])
        self.assertFalse(self.verify(final=FINAL.replace(b"-0.5",b"-0.51",1))["matches"])
        self.assertTrue(self.verify(final=FINAL.replace(b"-0.5",b"-0.500"))["matches"])

    def test_wire_framing_and_usage(self):
        self.assertTrue(self.verify(WIRE.replace(b"\n",b"\r\n"))["matches"])
        self.assertTrue(self.verify(b"\xef\xbb\xbf: comment\n"+WIRE)["matches"])
        self.assertTrue(self.verify(WIRE.replace(DONE,chunk([],usage={"total_tokens":3})+DONE))["matches"])
        for raw in (WIRE[:-1],WIRE[:-2],WIRE+FIRST,FIRST+NEXT+DONE,FIRST+NEXT+STOP+REPEAT+DONE,
                    FIRST+chunk([choice(1,"A")],ident="other")+STOP+DONE,FIRST+chunk([choice(1,"A"),choice(1,"A")])+STOP+DONE,
                    WIRE.replace(b'"index": 0',b'"index": 0, "index": 0',1)):
            with self.assertRaises(ValueError):
                self.verify(raw)
        with self.assertRaises(ValueError):
            review(WIRE,FINAL,2,"0"*64)

    def test_wire_decimal_not_binary_float_rounding(self):
        a=WIRE.replace(b"-0.5",b"-0.5000000000000000000000001",1)
        b=FINAL.replace(b"-0.5",b"-0.5000000000000000000000001",1)
        self.assertTrue(self.verify(a,b)["matches"])
        self.assertFalse(self.verify(a,FINAL)["matches"])

    def test_refusal_channel_not_interchangeable(self):
        c=choice(1,"A")
        c["delta"]={"refusal":"A"}
        c["logprobs"]={"refusal":c["logprobs"]["content"]}
        raw=FIRST+chunk([c])+STOP+DONE
        f=json.loads(projection([["中"],["A"]]))
        f["choices"][1]["refusal"]=f["choices"][1]["content"]
        f["choices"][1]["content"]=[]
        self.assertTrue(self.verify(raw,json.dumps(f).encode())["matches"])
        self.assertFalse(self.verify(raw,projection([["中"],["A"]]))["matches"])
