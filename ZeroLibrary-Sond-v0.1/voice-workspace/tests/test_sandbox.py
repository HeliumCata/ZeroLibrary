"""Offline checks for the non-production model paths, with no weight downloads."""

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
import fetch_assets
from check_smoke_asr import distance, normalize
from nano_smoke import prompt, utterance
from plan_casting import proposal

from zero_voice.files import load, sha


class Sandbox(unittest.TestCase):
    def test_no_reference_and_no_role_label(self):
        class Recorder:
            def __init__(self):
                self.data = []

            def encode(self, s):
                self.data.append(s)
                return [101]

        tok = Recorder()
        text, rev, _ = utterance("C021-T035")
        tokens = prompt(tok, text)
        self.assertEqual(tokens[-1], 6)
        self.assertNotIn(8, tokens)
        self.assertIn("REVIEW", rev)
        self.assertNotIn("[S1]", text)
        self.assertEqual(tok.data[2], "None")
        self.assertEqual(tok.data[4], text)

    def test_asr_keeps_mistakes(self):
        self.assertEqual(normalize("这 张图，好吗？"), "这张图好吗")
        self.assertEqual(distance("在看", "再看"), 1)
        self.assertEqual(distance("今天晚上", "今晚上"), 1)
        self.assertNotEqual(normalize("從"), normalize("从"))
        self.assertEqual(distance("", "多读"), 2)

    def test_proposal_is_not_approval(self):
        plan = proposal()
        self.assertEqual(plan, load("experiments/2026-12-23/R002.json"))
        self.assertFalse(plan["training"] or plan["upload"] or plan["paid_budget"])
        self.assertEqual({x["status"] for x in plan["requests"]}, {"planned"})
        self.assertEqual(len({x["text_sha256"] for x in plan["requests"]}), 1)
        self.assertEqual(len({x["speaker"] for x in plan["requests"]}), 2)
        self.assertGreater(
            plan["weight_bytes"],
            load("config/policy.json")["max_public_download_bytes_total_before_approval"],
        )

    def test_download_denied_before_network(self):
        (ROOT / "state/local").mkdir(exist_ok=True)
        with TemporaryDirectory(dir=ROOT / "state/local") as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config/policy.json").write_text(
                json.dumps(
                    {"max_public_download_bytes_total_before_approval": fetch_assets.RESERVE + 1}
                )
            )
            asset = {
                "file": "x",
                "repo": "foo/bar",
                "revision": "a" * 40,
                "size": 2,
                "sha256": sha(b"xy"),
            }
            (root / "config/nano.assets.json").write_text(json.dumps([asset]))
            with (
                patch.object(fetch_assets, "ROOT", root),
                patch.object(fetch_assets, "LOCAL", root),
                patch.object(fetch_assets, "urlopen") as network,
            ):
                with self.assertRaisesRegex(ValueError, "budget"):
                    fetch_assets.fetch("nano")
                path = fetch_assets.target(asset)
                path.parent.mkdir(parents=True)
                path.write_bytes(b"00")
                with self.assertRaisesRegex(ValueError, "refusing overwrite"):
                    fetch_assets.fetch("nano")
                self.assertEqual(path.read_bytes(), b"00")
                with self.assertRaises(ValueError):
                    fetch_assets.verify("nano")
                with self.assertRaises(ValueError):
                    fetch_assets.target(dict(asset, file="../../../../../escape"))
                network.assert_not_called()

    def test_model_revisions_and_graph_selection(self):
        reg = load("config/model_registry.json")
        bundles = {b["repo"]: b for b in load("licenses/upstream.lock.json")["bundles"]}
        for m in reg["models"]:
            if m["id"] == "moss_cloud":
                self.assertEqual(m["status"], "disabled")
                continue
            for key, prefix in [("checkpoint_candidate", ""), ("codec", "codec_")]:
                b = bundles[m[key]]
                self.assertEqual(m[prefix + "revision"], b["revision"])
                self.assertEqual(m[prefix + "weight_bytes"], sum(a["size"] for a in b["weights"]))
            self.assertIsNone(m["measured_peak_vram_bytes"])
        nano = fetch_assets.assets("nano")
        self.assertFalse(any(x["file"].endswith((".py", ".wav", ".bin")) for x in nano))
        for x in nano:
            self.assertEqual(bundles[x["repo"]]["revision"], x["revision"])
        self.assertEqual(sum(x["size"] for x in nano), 716889409)
