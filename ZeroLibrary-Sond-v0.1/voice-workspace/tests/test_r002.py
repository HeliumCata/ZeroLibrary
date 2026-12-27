"""Lightweight, offline failure-path checks. No model initialization, generation or approval."""

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
import fetch_r002 as fetch
import r002_batch
from plan_r006 import proposal as remaining_proposal
from r002_batch import reserve_batch, stop_reason, validate_imposed
from r002_common import GIB, coverage, inputs
from r002_review import new_code, transcript_state
from r002_worker import gate

from zero_voice.files import load


class R002Tests(unittest.TestCase):
    def test_plan_frozen_and_inputs(self):
        plan = fetch.approved_plan()
        self.assertEqual(len(plan["requests"]), 6)
        for request in plan["requests"]:
            self.assertIn("翻页", inputs(request)[0])
            with self.assertRaises(ValueError):
                inputs({**request, "instruction_sha256": "changed"})

    def test_follow_up_is_only_the_five_unstarted_requests(self):
        old = fetch.approved_plan()
        new = remaining_proposal()
        self.assertEqual(new, load("experiments/2026-12-23/R006.json"))
        self.assertEqual(new["requests"], old["requests"][1:])
        self.assertEqual(new["status"], "pending")
        self.assertEqual(new["extra_download_cap_bytes"], 0)
        self.assertEqual(new["params"], old["params"])
        self.assertFalse(
            any(new[k] for k in ("canonical", "upload", "training", "publishable", "gpu_hours"))
        )

    def test_approval_is_explicit(self):
        receipt = load("state/R002.approval.json")
        for change in ({"approved": False}, {"plan_sha256": "another"}, {"plan": "../outside"}):
            with (
                patch.object(fetch, "load", return_value={**receipt, **change}),
                self.assertRaises(ValueError),
            ):
                fetch.approved_plan()

    def test_one_shot(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "state/local/tmp") as d:
            p = Path(d) / "batch"
            reserve_batch(p)
            (p / "private/test").write_text("protected")
            with self.assertRaises(FileExistsError):
                reserve_batch(p)
            self.assertEqual((p / "private/test").read_text(), "protected")

    def test_unlimited_and_excess_caps_rejected(self):
        bounds = {
            "cpu.max": "400000 100000",
            "cpu.weight": "10",
            "memory.high": str(19 * GIB),
            "memory.max": str(22 * GIB),
            "memory.swap.max": "0",
        }
        validate_imposed(bounds)
        for key, value in [
            ("cpu.max", "max 100000"),
            ("cpu.max", "400001 100000"),
            ("cpu.weight", "100"),
            ("memory.high", "max"),
            ("memory.max", str(23 * GIB)),
            ("memory.swap.max", "max"),
        ]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate_imposed({**bounds, key: value})

    def test_protect_shared_host(self):
        normal = {
            "available": 45 * GIB,
            "worker_rss": GIB,
            "psi_some_avg10": 0,
            "psi_full_avg10": 0,
        }
        self.assertIsNone(stop_reason(normal, True))
        self.assertEqual(stop_reason({**normal, "available": 43 * GIB}, True), "MEM_AVAILABLE")
        self.assertIsNone(stop_reason({**normal, "available": 25 * GIB}))
        for key, value, reason in [
            ("available", 24 * GIB - 1, "MEM_AVAILABLE"),
            ("worker_rss", 20 * GIB, "RSS_LIMIT"),
            ("psi_some_avg10", 1, "MEM_PRESSURE"),
            ("psi_full_avg10", 0.1, "MEM_PRESSURE"),
        ]:
            self.assertEqual(stop_reason({**normal, key: value}), reason)

    def test_transfer_ceiling_before_network(self):
        with (
            tempfile.TemporaryDirectory(dir=ROOT / "state/local/tmp") as d,
            patch.object(fetch, "LOCAL", Path(d)),
        ):
            path = Path(d) / "transfers.jsonl"
            path.write_text(json.dumps({"status": "reserved", "charged": 23}) + "\n")
            obj = fetch.Downloader({"extra_download_cap_bytes": fetch.RESERVE + 24})
            with (
                patch.object(fetch.urllib.request, "urlopen") as request,
                self.assertRaises(ValueError),
            ):
                obj.block(
                    (
                        {"name": "config.json", "size": 2, "repo": "sample", "revision": "hash"},
                        -1,
                        0,
                        2,
                    )
                )
            request.assert_not_called()

    def test_monitor_accepts_clean_exit_and_stops_on_clock_or_error(self):
        normal = {
            "available": 46 * GIB,
            "worker_rss": GIB,
            "psi_some_avg10": 0,
            "psi_full_avg10": 0,
            "group_peak": GIB,
        }
        report = {"min_available": 48 * GIB, "sampled_worker_peak": 0, "group_peak": 0}
        with (
            tempfile.TemporaryDirectory(dir=ROOT / "state/local/tmp") as d,
            patch.object(r002_batch, "PRIVATE", Path(d)),
            patch.object(r002_batch, "snapshot", return_value=normal),
        ):
            proc = Mock(pid=123)
            proc.poll.return_value = 0
            r002_batch.monitor(proc, None, time.monotonic() + 60, "TEST", report)
            self.assertEqual(report["min_available"], 46 * GIB)
            with self.assertRaisesRegex(RuntimeError, "TIMEOUT"):
                r002_batch.monitor(proc, None, time.monotonic() - 1, "TEST", report)
            proc.poll.return_value = 17
            with self.assertRaisesRegex(RuntimeError, "exit 17"):
                r002_batch.monitor(proc, None, time.monotonic() + 60, "TEST", report)
            with (
                patch.object(
                    r002_batch, "snapshot", return_value={**normal, "available": 18 * GIB}
                ),
                self.assertRaisesRegex(RuntimeError, "MEM_AVAILABLE"),
            ):
                r002_batch.monitor(proc, None, time.monotonic() + 60, "TEST", report)

    def test_range_recovery_has_no_overlap_or_gaps(self):
        coverage([(4, 5), (0, 4), (9, 1)], 10)
        for invalid in ([(0, 4), (5, 5)], [(0, 6), (5, 5)], [(0, 9)], [(0, 0), (0, 10)]):
            with self.assertRaises(ValueError):
                coverage(invalid, 10)

    def test_signal_rejections(self):
        row = {
            "out_of_range": 0,
            "peak": 0.8,
            "active_20ms_blocks_above_minus50dbfs": 155,
            "longest_quiet_seconds": 0.2,
            "seconds": 4.5,
        }
        gate(row)
        for k, v in (
            ("peak", 1.0),
            ("out_of_range", 1),
            ("active_20ms_blocks_above_minus50dbfs", 0),
            ("longest_quiet_seconds", 2.0),
            ("seconds", 0.5),
        ):
            with self.assertRaises(ValueError):
                gate({**row, k: v})

    def test_blind_codes_and_text_audit(self):
        ids = set()
        for _ in range(30):
            code = new_code(ids)
            self.assertRegex(code, r"^[A-Z][2-9][A-Z][2-9]$")
            self.assertNotIn(code, ids)
            ids.add(code)
        example = {
            "expected": "翻页",
            "observed": "翻頁",
            "raw_transcript": "翻頁。",
            "edits": 1,
            "result": "REVIEW",
        }
        self.assertEqual(transcript_state("翻页", example), "listen_for_words")
        with self.assertRaises(ValueError):
            transcript_state("翻页", {**example, "result": "MATCH"})
        self.assertEqual(
            transcript_state(
                "翻页。",
                {
                    **example,
                    "raw_transcript": " 翻页",
                    "observed": "翻页",
                    "result": "MATCH",
                    "edits": 0,
                },
            ),
            "audition",
        )
