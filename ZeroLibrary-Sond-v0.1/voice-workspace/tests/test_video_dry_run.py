import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from video_dry_run import (
    ceil_frame,
    consume,
    floor_frame,
    nearest_frame,
    preview_fixture,
)


def fixture():
    return json.loads((ROOT / "examples/render_manifest.fixture.json").read_text())


def production_shape():
    value = fixture()
    value.update(artifact_kind="real", status="approved", approval_ref="approval-example")
    value["total_samples"] = 100_100
    value["turns"] = [
        {
            "turn_id": "A",
            "speaker": "akari",
            "display_text": "A",
            "spoken_text": "A",
            "start_sample": 0,
            "end_sample": 44_100,
            "duration_samples": 44_100,
            "pause_after_samples": 1_000,
            "audio_path": "turns/A.wav",
            "audio_sha256": "a" * 64,
            "reference_revision": "r1",
            "model_revision": "m1",
            "run_id": "r1",
            "qc_status": "approved",
            "alignment_level": "turn",
            "alignment_path": None,
            "events": [{"event_id": "late", "kind": "cue", "sample": None, "status": "unresolved"}],
            "controls": [],
        },
        {
            "turn_id": "B",
            "speaker": "shiori",
            "display_text": "B",
            "spoken_text": "B",
            "start_sample": 45_100,
            "end_sample": 100_000,
            "duration_samples": 54_900,
            "pause_after_samples": 100,
            "audio_path": "turns/B.wav",
            "audio_sha256": "b" * 64,
            "reference_revision": "r1",
            "model_revision": "m1",
            "run_id": "r1",
            "qc_status": "approved",
            "alignment_level": "turn",
            "alignment_path": None,
            "events": [],
            "controls": [],
        },
    ]
    return value


class VideoDryRunTests(unittest.TestCase):
    def test_fractional_fps_uses_absolute_clock(self):
        self.assertEqual(nearest_frame(48_000, 48_000, 30_000, 1_001), 30)
        self.assertEqual(nearest_frame(96_000, 48_000, 30_000, 1_001), 60)
        self.assertEqual(floor_frame(48_000, 48_000, 30_000, 1_001), 29)
        self.assertEqual(ceil_frame(48_000, 48_000, 30_000, 1_001), 30)

    def test_fixture_rejected(self):
        with self.assertRaisesRegex(ValueError, "UNAPPROVED_ARTIFACT"):
            consume(fixture(), 30, 1)

    def test_fixture_preview_contains_timing_and_unresolved(self):
        result = preview_fixture(fixture(), 30_000, 1_001)
        self.assertEqual(
            result["total_frame_nearest"], nearest_frame(321_600, 48_000, 30_000, 1_001)
        )
        self.assertEqual(result["turns"][1]["start_sample"], 168_000)
        self.assertEqual(
            result["turns"][1]["start_frame_floor"], floor_frame(168_000, 48_000, 30_000, 1_001)
        )
        self.assertEqual(result["events"][0]["status"], "unresolved")
        self.assertIsNone(result["events"][0]["nearest_frame"])
        self.assertFalse(result["consumed"])

    def test_fixture_preview_rejects_cli_bad_timeline(self):
        folder = ROOT / "state/local/video-tests"
        folder.mkdir(parents=True, exist_ok=True)
        bad = fixture()
        bad["turns"][1]["start_sample"] -= 1
        path = folder / "bad-timeline.json"
        path.write_text(json.dumps(bad))
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/video_dry_run.py"),
                str(path),
                "--fps-num",
                "30000",
                "--fps-den",
                "1001",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("TIMELINE_GAP_OR_OVERLAP", result.stderr)
        path.unlink()

    def test_fixture_preview_rejects_bad_rate_in_cli(self):
        path = ROOT / "state/local/video-tests/bad-rate.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(fixture()))
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/video_dry_run.py"),
                str(path),
                "--fps-num",
                "30000",
                "--fps-den",
                "0",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("INVALID_CLOCK", result.stderr)
        path.unlink()

    def test_cli_retains_unresolved_event(self):
        path = ROOT / "state/local/video-tests/unresolved.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        data = fixture()
        data["turns"][0]["events"][0].update(sample=None, status="unresolved")
        path.write_text(json.dumps(data))
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/video_dry_run.py"), str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["events"][0]["status"], "unresolved")
        self.assertIsNone(output["events"][0]["nearest_frame"])
        path.unlink()

    def test_unresolved_event_rejected(self):
        with self.assertRaisesRegex(ValueError, "UNRESOLVED_EVENT"):
            consume(production_shape(), 30, 1)

    def test_pause_and_role_partition(self):
        obj = production_shape()
        obj["turns"][0]["events"] = []
        result = consume(obj, 30_000, 1_001)
        self.assertEqual(result["role_tracks"], {"shiori": ["B"], "akari": ["A"]})
        self.assertEqual(result["total_samples"], 100_100)
        self.assertEqual(
            result["total_frame_nearest"], nearest_frame(100_100, 48_000, 30_000, 1_001)
        )
        self.assertNotIn("left", json.dumps(result).lower())
        self.assertNotIn("right", json.dumps(result).lower())

    def test_gap_or_overlap_rejected(self):
        obj = production_shape()
        obj["turns"][0]["events"] = []
        obj["turns"][1]["start_sample"] += 1
        obj["turns"][1]["duration_samples"] -= 1
        with self.assertRaisesRegex(ValueError, "TIMELINE_GAP_OR_OVERLAP"):
            consume(obj, 30, 1)

    def test_event_outside_turn_rejected(self):
        obj = production_shape()
        obj["turns"][0]["events"] = [
            {"event_id": "x", "kind": "cue", "sample": 44_101, "status": "resolved"}
        ]
        with self.assertRaisesRegex(ValueError, "EVENT_OUTSIDE_TURN"):
            consume(obj, 30, 1)


if __name__ == "__main__":
    unittest.main()
