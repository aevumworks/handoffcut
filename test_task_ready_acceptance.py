import copy
import hashlib
import random
import unittest
from task_graph_store import encode
from task_ready_plan import plan
from task_ready_acceptance import expected_plan,review

def approval(rows,costs):
    return {"snapshot":{"store_id":"1"*32,"revision":0,
            "sha256":hashlib.sha256(encode(rows).encode()).hexdigest(),"graph":rows},"costs":costs}

def row(k,status="open",deps=()):
    return {"id":k,"status":status,"dependencies":list(deps)}

class VerifyPlan(unittest.TestCase):
    def test_diamond(self):
        a=approval([row("a"),row("b",deps=["a"]),row("c",deps=["a"]),row("d",deps=["b","c"]),row("z","blocked"),row("x","closed")],
                   {"a":2,"b":3,"c":4,"d":5,"z":100,"x":100})
        output=expected_plan(a)
        self.assertEqual(output["ready"],[{"id":"a","priority":14,"unfinished_impact_count":4}])
        self.assertTrue(review(a,output)["accepted"])
        changed=copy.deepcopy(output);changed["ready"][0]["priority"]+=5
        self.assertEqual(review(a,changed)["differences"],["ready"])
        changed=copy.deepcopy(output);changed["ready_count"]=True
        self.assertEqual(review(a,changed)["differences"],["ready_count"])

    def test_producer_matrix(self):
        for seed in range(128):
            rnd=random.Random(seed);rows=[];costs={}
            for i in range(24):
                k=f"T{i:02}";deps=sorted({rnd.choice(rows)["id"] for _ in range(rnd.randrange(4))}) if rows else []
                can_close=all(next(r for r in rows if r["id"]==d)["status"]=="closed" for d in deps)
                status=rnd.choice(["open","blocked","in_progress","closed"] if can_close else ["open","blocked","in_progress"])
                rows.append(row(k,status,deps));costs[k]=rnd.randrange(40)
            rnd.shuffle(rows)
            a=approval(rows,costs)
            actual={"status":"snapshot_plan","current":{k:v for k,v in a["snapshot"].items() if k!="graph"},**plan(rows,costs)}
            self.assertTrue(review(a,actual)["accepted"])
            actual["current"]["revision"]+=1
            self.assertFalse(review(a,actual)["accepted"])

    def test_invalid_approval(self):
        a=approval([row("a")],{"a":4})
        a["snapshot"]["sha256"]="0"*64
        with self.assertRaises(ValueError):expected_plan(a)
        a=approval([row("a")],{"a":True})
        with self.assertRaises(ValueError):expected_plan(a)

if __name__=="__main__":unittest.main()
