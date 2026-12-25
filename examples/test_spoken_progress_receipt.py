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


if __name__ == "__main__":
    unittest.main()
