"""冻结协议、gzip检查点和断点恢复的有限开发测试。"""
from pathlib import Path
import copy
import gzip
import json
import tempfile
import unittest

from r34_formal import build_protocol, run_protocol, validate_protocol
from r34_inputs import fingerprint


class FormalTests(unittest.TestCase):
    def test_main_design_is_predeclared_and_seed_domains_distinct(self):
        protocol = build_protocol("main")
        validate_protocol(protocol)
        self.assertEqual(protocol["design"]["cells"], 1800)
        self.assertEqual(protocol["design"]["worlds"], 7200)
        self.assertEqual(len(protocol["graph_records"]), 30)
        self.assertEqual(len({r["weights_hash"] for r in protocol["graph_records"]}), 30)
        by_context = {}
        for unit in protocol["units"]:
            key = unit["topology"], unit["graph_index"], unit["repeat"], unit["peak"]
            by_context.setdefault(key, set()).add(unit["seed"])
        self.assertEqual(len(by_context), 600)
        self.assertTrue(all(len(seeds) == 1 for seeds in by_context.values()))
        self.assertEqual(len({next(iter(seeds)) for seeds in by_context.values()}), 600)
        self.assertNotIn(20261004, {next(iter(seeds)) for seeds in by_context.values()})
        self.assertTrue(all("\\" not in key for key in protocol["source_hashes"]))

    def test_protocol_and_source_mutations_are_rejected(self):
        protocol = build_protocol("test")
        broken = copy.deepcopy(protocol)
        broken["config"]["budget"] += 1
        with self.assertRaises(AssertionError):
            validate_protocol(broken)
        broken = copy.deepcopy(protocol)
        broken["source_hashes"][next(iter(broken["source_hashes"]))] = "wrong"
        broken["protocol_sha256"] = fingerprint({k: v for k, v in broken.items() if k != "protocol_sha256"})
        with self.assertRaises(AssertionError):
            validate_protocol(broken)

    def test_checkpoint_resume_and_corrupt_archive_rejection(self):
        protocol = build_protocol("test")
        # 用户已授权仅在工作区专用目录创建／清理本测试新建的临时产物。
        scratch = Path(__file__).resolve().parent / "_test_tmp"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="r34-test-", dir=scratch) as temporary:
            folder = Path(temporary).resolve()
            assert folder.parent == scratch.resolve()
            first = run_protocol(protocol, folder, limit=1)
            self.assertEqual(first, dict(complete=False, cells=1, added=1))
            records = [json.loads(l) for l in (folder / "progress.jsonl").read_text(encoding="utf-8").splitlines()]
            archive = folder / records[0]["file"]
            with gzip.open(archive, "rt", encoding="utf-8") as handle:
                payload = json.load(handle)
            self.assertEqual(payload["protocol_sha256"], protocol["protocol_sha256"])
            self.assertEqual(len(records[0]["rows"]), 4)
            resumed = run_protocol(protocol, folder)
            self.assertTrue(resumed["complete"])
            self.assertEqual(resumed["cells"], 8)
            before = (folder / "progress.jsonl").read_bytes()
            self.assertEqual(run_protocol(protocol, folder)["added"], 0)
            self.assertEqual(before, (folder / "progress.jsonl").read_bytes())
            with archive.open("ab") as handle:
                handle.write(b"corrupted")
            with self.assertRaises(AssertionError):
                run_protocol(protocol, folder)


if __name__ == "__main__":
    unittest.main()
