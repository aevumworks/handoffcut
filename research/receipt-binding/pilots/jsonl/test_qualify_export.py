import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from demo import VIEWS, run
from qualify_export import qualify


class TestExternalQualification(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name) / "fixture"
        run(self.base)

    def check_view(self, index, path=None, **overrides):
        world, cut, options = VIEWS[index - 1]
        kwargs = {k: v for k, v in options.items() if k in ("scope", "history", "replay")}
        kwargs = dict(kwargs, cutoff=cut, **overrides)
        return qualify(self.base / "physical" / world, path or self.export_path(index), **kwargs)

    def export_path(self, index):
        return self.base / "exports" / f"q{index:02}.jsonl"

    def mutate(self, index, fn):
        view = json.loads(self.export_path(index).read_text())
        fn(view)
        path = self.base / f"changed-{index}.jsonl"
        path.write_text(json.dumps(view) + "\n")
        return path

    def test_generated_views(self):
        results = [self.check_view(i) for i in range(1, len(VIEWS) + 1)]
        self.assertEqual(sum(x["covers_full_history"] for x in results), 7)
        self.assertEqual(results[2]["checked_rows"], 2)
        self.assertEqual(results[2]["checked_distinct"], 1)
        self.assertEqual(results[12]["latest_tie_order_not_checked"], ["ochre"])

    def test_high_watermark_does_not_excuse_omitted_history(self):
        path = self.mutate(6, lambda v: v["records"].pop(0))
        with self.assertRaisesRegex(ValueError, "omits physical effects"):
            self.check_view(6, path)

    def test_capture_cannot_mint_wrong_sink_or_wrong_time(self):
        for key, val in (("effect_id", ["ochre", "comet"]), ("committed_at", 16)):
            with self.subTest(key=key):
                path = self.mutate(2, lambda v: v["records"][0].update({key: val}))
                with self.assertRaisesRegex(ValueError, "not supported"):
                    self.check_view(2, path)

    def test_authoritative_envelope_remains_external(self):
        for key, val in (("scope", ["iris"]), ("through", 18), ("history", "latest-only"),
                         ("operation", "other-operation")):
            with self.subTest(key=key):
                path = self.mutate(2, lambda v: v.update({key: val}))
                with self.assertRaisesRegex(ValueError, "declared envelope"):
                    self.check_view(2, path)

    def test_late_effect_cannot_be_inserted_into_earlier_cut(self):
        path = self.mutate(6, lambda v: v["records"].append(
            {"effect_id": ["iris", "lark"], "committed_at": 17}))
        with self.assertRaisesRegex(ValueError, "not supported"):
            self.check_view(6, path)

    def test_latest_only_can_be_stale_even_if_row_is_real(self):
        path = self.mutate(5, lambda v: v["records"][0].update(
            {"effect_id": ["iris", "fern"], "committed_at": 8}))
        with self.assertRaisesRegex(ValueError, "older tick"):
            self.check_view(5, path)

    def test_duplicate_json_members_are_not_silently_overwritten(self):
        path = self.base / "duplicate.jsonl"
        source = self.export_path(2).read_text()
        path.write_text(source.replace('{"history":', '{"through":1,"history":', 1))
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            self.check_view(2, path)


    def test_undeclared_replay_or_dropped_replay_is_rejected(self):
        more = self.mutate(2, lambda v: v["records"].append(v["records"][0]))
        fewer = self.mutate(3, lambda v: v["records"].pop())
        for index, path in ((2, more), (3, fewer)):
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, "multiplicity"):
                self.check_view(index, path)

    def test_missing_excluded_authority_blocks_physical_truth(self):
        (self.base / "physical" / "c" / "ochre.jsonl").unlink()
        with self.assertRaises(FileNotFoundError):
            self.check_view(9)
