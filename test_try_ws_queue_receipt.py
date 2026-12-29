import json,unittest
from pathlib import Path
from try_ws_queue_receipt import run
class QueueTrial(unittest.TestCase):
    def test_pinned_capture(self):
        r=run();self.assertEqual(r,json.loads(Path(__file__).with_name('try-ws-queue-observed.json').read_text(encoding='utf8')))
        self.assertTrue(r['outcomes']['after_peer']['matched']);self.assertEqual(r['outcomes']['after_peer']['uncertain_write_attempts'],1)
        self.assertFalse(r['outcomes']['before_peer']['matched'])
