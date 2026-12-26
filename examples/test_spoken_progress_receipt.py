import copy
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("progress", Path(__file__).with_name("spoken-progress-receipt.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture():
    return {"complete": True, "clock_aligned": True, "progress_opt_in": True,
            "events": [
                {"type":"task_started","task":"a","ms":1},
                {"type":"task_started","task":"b","ms":2},
                {"type":"finding_verified","task":"a","finding":"f","ms":4},
                {"type":"task_done","task":"a","ms":5},
                {"type":"working_report","report":"r","finding":"f","ms":6},
                {"type":"audio_started","report":"r","ms":7},
                {"type":"task_done","task":"b","ms":10},
                {"type":"final_report","ms":11},
            ]}


class ProgressTests(unittest.TestCase):
    def test_early_witness(self):
        r = module.audit(fixture())
        self.assertEqual(r, {"verdict":"yes","progress_opt_in":True,
                             "audio_after_verified_ms":3,"audio_after_report_ms":1,
                             "audio_before_final_ms":4,"audio_before_other_completion_ms":3})

    def test_queue_is_not_playback(self):
        data = fixture(); data["events"][5]["type"] = "audio_queued"
        self.assertEqual(module.audit(data)["verdict"], "no")
        data["complete"] = False
        self.assertEqual(module.audit(data)["verdict"], "unknown")

    def test_after_completion_wrong_report_and_tie(self):
        for change, verdict in (({"ms": 11}, "no"), ({"report": "unrelated"}, "no"),
                                ({"ms": 10}, "unknown")):
            data = fixture(); data["events"][5].update(change)
            self.assertEqual(module.audit(data)["verdict"], verdict)

    def test_clock_alignment_and_partial_trace(self):
        data = fixture(); data["clock_aligned"] = False
        self.assertEqual(module.audit(data)["verdict"], "unknown")
        data = fixture(); data["events"].pop()
        data["complete"] = False
        self.assertEqual(module.audit(data)["verdict"], "unknown")

    def test_invalid_duplicate_and_reversed_task(self):
        data = fixture(); data["events"].append(copy.deepcopy(data["events"][0]))
        with self.assertRaises(ValueError):module.audit(data)
        data = fixture(); data["events"][6]["ms"] = 0
        with self.assertRaises(ValueError):module.audit(data)


class BoundedProgressTests(unittest.TestCase):
    def test_nominal_early_but_overlapping_is_unknown(self):
        data=fixture()
        for event in data["events"]:
            event["ms"]*=100
        # Playback 770 +/- 3 and other task completion 774 +/- 2.
        data["events"][5].pop("ms")
        data["events"][5].update(earliest_ms=767,latest_ms=773)
        data["events"][6].pop("ms")
        data["events"][6].update(earliest_ms=772,latest_ms=776)
        self.assertEqual(module.audit(data)["verdict"],"unknown")
        data["events"][6].update(earliest_ms=808,latest_ms=812)
        r=module.audit(data)
        self.assertEqual(r["verdict"],"yes")
        self.assertEqual(r["audio_before_other_completion_ms_bounds"],[35,45])
        self.assertNotIn("audio_before_other_completion_ms",r)
        data["events"][5].update(earliest_ms=818,latest_ms=822)
        self.assertEqual(module.audit(data)["verdict"],"no")

    def test_invalid_and_missing_clock(self):
        data=fixture(); event=data["events"][5]
        event.pop("ms"); event.update(earliest_ms=6,latest_ms=7)
        data["clock_aligned"]=False
        self.assertEqual(module.audit(data)["verdict"],"unknown")
        for pair in ((8,7),(-1,7),(True,7)):
            event.update(earliest_ms=pair[0],latest_ms=pair[1])
            with self.assertRaises(ValueError):module.audit(data)

    def test_weak_chain_feasibility_against_independent_integer_oracle(self):
        from itertools import product
        bands=[(0,0),(0,1),(1,1),(1,2)]
        checked=0
        for intervals in product(bands,repeat=7):
            actual=False
            for a,v,r,p,b,d,f in product(*(range(lo,hi+1) for lo,hi in intervals)):
                if a<=v<=r<=p<=f and b<=p<=d:
                    actual=True; break
            self.assertEqual(module.weak_chain_possible(*intervals),actual)
            # Independently enumerate all feasible timestamp assignments,
            # then compare one fully linked receipt, not just an isolated edge.
            if intervals[4][0] <= intervals[5][1]:
                assignment_strict=all(a<=v<r<p<f and b<p<d for a,v,r,p,b,d,f in
                    product(*(range(lo,hi+1) for lo,hi in intervals)))
                data=fixture()
                del data["events"][3] # source task completion is not an edge
                for event,(lo,hi) in zip(data["events"],[intervals[i] for i in (0,4,1,2,3,5,6)]):
                    event.pop("ms")
                    event.update(earliest_ms=lo,latest_ms=hi)
                expected="yes" if assignment_strict else ("unknown" if actual else "no")
                self.assertEqual(module.audit(data)["verdict"],expected)
            checked+=1
        self.assertEqual(checked,16384)


if __name__ == "__main__":
    unittest.main()
