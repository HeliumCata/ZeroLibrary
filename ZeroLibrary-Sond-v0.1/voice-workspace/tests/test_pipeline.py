"""All temporary files, including tiny synthetic WAV fixtures, stay under state/local."""

import sys
import unittest
import wave
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from check_sources import read_source

from zero_voice.contracts import check_episode, check_manifest, check_wav
from zero_voice.director import reading
from zero_voice.files import encode, inside, load, parse, sha
from zero_voice.ingest import corpus_episode
from zero_voice.mock import MockAdapter, run_mock

INVALID = (ValueError, ValidationError)


class Pipeline(unittest.TestCase):
    def setUp(self):
        (ROOT / "state/local").mkdir(exist_ok=True)
        tmp = TemporaryDirectory(dir=ROOT / "state/local")
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.ep = load("examples/episode.fixture.json")
        self.first = self.ep["turns"][0]

    def render(self, **kw):
        folder, stats = run_mock(encode(self.ep), self.out, **kw)
        return load(folder / "manifest.json"), load(folder / "plan.json"), stats

    def test_duplicate_or_missing(self):
        for key, value in [
            ("turn_id", "U002"),
            ("turn_id", "../outside"),
            ("speaker", "nobody"),
            ("display_text", "  "),
            ("pause_after_ms", -1),
            ("language", "zh-cn"),
        ]:
            bad = deepcopy(self.ep)
            bad["turns"][0][key] = value
            with self.subTest(key=key), self.assertRaises(INVALID):
                check_episode(bad)
        del self.first["speaker"]
        with self.assertRaises(ValidationError):
            self.render()

    def test_invalid_json(self):
        for bad in (b'{"x":1,"x":2}', b"NaN", b"1e9999", b'"\\ud800"', b"\xff"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(bad)

    def test_approval(self):
        for status, ref in [("draft", None), ("approved", "unverified"), ("fixture", "fake")]:
            self.ep["approval"] = {"status": status, "reference": ref}
            with self.assertRaises(INVALID):
                self.render()
        self.assertFalse(list(self.out.iterdir()))

    def test_mock_immutable_and_unpublishable(self):
        m, plan, stats = self.render()
        self.assertFalse(stats["publishable"])
        self.assertFalse(list(self.out.rglob("*.wav")))
        self.assertIsNone(m["turns"][0]["audio_path"])
        self.assertNotIn("thoughtful_expression", plan["turns"][0]["request"]["compiled_input"])
        for key, val in [
            ("status", "approved"),
            ("artifact_kind", "real"),
            ("total_samples", 1),
            ("script_sha256", "0" * 64),
        ]:
            with self.subTest(key=key), self.assertRaises(INVALID):
                check_manifest(self.ep, dict(m, **{key: val}), sha(encode(self.ep)))
        for key, val in [
            ("duration_samples", 0),
            ("start_sample", 20),
            ("end_sample", 800000),
            ("pause_after_samples", 0),
            ("audio_path", "fake.wav"),
            ("qc_status", "approved"),
            ("display_text", "changed"),
            ("alignment_level", "word"),
        ]:
            modified = deepcopy(m)
            modified["turns"][0][key] = val
            with self.subTest(key=key), self.assertRaises(INVALID):
                check_manifest(self.ep, modified, sha(encode(self.ep)))

    def test_control_and_anchor(self):
        perf = self.first["performance"]
        perf["unrecognized"] = 1
        with self.assertRaises(ValidationError):
            self.render()
        perf.pop("unrecognized")
        perf["pauses"] = [{"required": True, "duration_ms": 30, "anchor": {"kind": "turn_start"}}]
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED_CONTROL"):
            self.render()
        self.assertFalse(list(self.out.rglob("manifest.json")))
        perf["pauses"][0]["required"] = False
        vis = self.first["visual_events"][0]
        self.first["audio_events"] = [dict(vis)]
        with self.assertRaisesRegex(ValueError, "duplicate event"):
            self.render()
        self.first["audio_events"][0]["event_id"] = "breath"
        vis["anchor"] = {"kind": "text_span", "span": {"start": 0, "end": 2}}
        m, p, _ = self.render()
        self.assertTrue(all(v["status"] == "unsupported" for v in p["turns"][0]["controls"]))
        self.assertTrue(all(e["sample"] is None for e in m["turns"][0]["events"]))
        for sample in (1, m["total_samples"] + 1):
            m["turns"][0]["events"][0].update(sample=sample, status="resolved")
            with self.assertRaises(ValueError):
                check_manifest(self.ep, m, sha(encode(self.ep)))

    def test_cache_revision_and_timeline(self):
        m0, p0, s0 = self.render()
        old = self.out / s0["run_id"] / "manifest.json"
        self.assertEqual(self.render()[2]["attempts"], 0)
        self.first["display_text"] += "真的？"
        self.ep["script_revision"] = "fixture-002"
        m1, p1, s1 = self.render()
        self.assertEqual((s1["attempts"], s1["hits"]), (1, 1))
        self.assertEqual(p0["turns"][1]["cache_key"], p1["turns"][1]["cache_key"])
        self.assertNotEqual(m0["turns"][1]["start_sample"], m1["turns"][1]["start_sample"])
        self.assertEqual(load(old), m0)
        self.first["pause_after_ms"] += 1
        m2, _, s2 = self.render()
        self.assertEqual(s2["hits"], 2)
        self.assertEqual(m2["total_samples"] - m1["total_samples"], 48)
        self.first["performance"]["intensity"] = 0.1
        self.assertEqual(self.render()[2]["misses"], 1)
        lex = load("pronunciation/lexicon.json")
        lex["version"] = "changed"
        self.assertEqual(self.render(lexicon=lex)[2]["misses"], 2)

    def test_corrupt_cache_and_concurrent_workers(self):
        with ThreadPoolExecutor(2) as pool:
            runs = list(pool.map(lambda _: self.render(), range(2)))
        self.assertEqual(sum(x[2]["attempts"] for x in runs), 2)
        self.assertEqual(len(list(self.out.rglob("manifest.json"))), 2)
        file = next((self.out / "cache").glob("*.json"))
        obj = load(file)
        obj["result"]["duration_samples"] = 1
        file.write_bytes(encode(obj))
        with self.assertRaisesRegex(ValueError, "corrupt cache"):
            self.render()

    def test_timeout_bound_recovery(self):
        class Timeout(MockAdapter):
            def synthesize(self, request):
                if request["speaker"] == "akari":
                    raise TimeoutError("offline")
                return super().synthesize(request)

        with self.assertRaises(TimeoutError):
            self.render(adapter=Timeout())
        record = load(next(self.out.rglob("run.json")))
        self.assertEqual(record["status"], "FAILED")
        self.assertEqual(len(record["errors"]), 3)
        self.assertFalse(list(self.out.rglob("manifest.json")))
        self.assertEqual(self.render()[2]["misses"], 1)

    def test_paths_and_wav(self):
        package = self.out / "package"
        package.mkdir()
        file = self.out / "test.wav"
        with wave.open(str(file), "wb") as wav:
            wav.setparams((1, 2, 48000, 0, "NONE", "fixture"))
            wav.writeframes(b"\x01\x00" * 100)
        t = {
            "audio_path": file.name,
            "duration_samples": 100,
            "audio_sha256": sha(file.read_bytes()),
        }
        check_wav(self.out, t, 48000, 1)
        (package / file.name).symlink_to(file)
        for path in ("../test.wav", str(file), file.name):
            with self.assertRaises(ValueError):
                inside(package, path)
        for key, value in [
            ("audio_sha256", "0" * 64),
            ("duration_samples", 101),
            ("audio_path", "absent.wav"),
        ]:
            with self.assertRaises(ValueError):
                check_wav(self.out, dict(t, **{key: value}), 48000, 1)
        for rate, ch in [(22050, 1), (48000, 2)]:
            with self.assertRaises(ValueError):
                check_wav(self.out, t, rate, ch)
        file.write_bytes(file.read_bytes()[:-1])
        with self.assertRaisesRegex(ValueError, "truncated"):
            check_wav(self.out, dict(t, audio_sha256=sha(file.read_bytes())), 48000, 1)

    def test_proposed_and_longest(self):
        text = "看TDDFT、TDDFT2、TDDFT model、1300 K、300 K。"
        self.first["display_text"] = text
        lex = load("pronunciation/lexicon.json")
        spoken, _, issues = reading(self.first, lex, "physics")
        self.assertEqual(spoken, text)
        self.assertEqual(len(issues), 3)
        for rule in lex["entries"]:
            rule.update(status="approved", source="synthetic unit test only")
        lex["entries"].append(dict(lex["entries"][0], term="TDDFT model", reading="长词"))
        spoken, spans, issues = reading(self.first, lex, "physics")
        self.assertEqual(spoken, "看T D D F T、TDDFT2、长词、1300 K、三百开尔文。")
        self.assertEqual(reading(self.first, lex, "different")[0], text)
        self.assertEqual(spans[-1]["spoken"][1], len(spoken))
        self.assertFalse(issues)
        self.assertEqual(self.first["display_text"], text)


class Corpus(unittest.TestCase):
    def test_two_trial_revisions(self):
        for version, count in [("v2", 12), ("v2-re", 10)]:
            base = "ZeroLibrary-Corpus-v0.1/reviews/C021-" + version
            md, rows, txt = [read_source(base + s) for s in (".md", ".jsonl", "-moss-ttsd.txt")]
            ep, provenance = corpus_episode(version, md, rows, txt)
            self.assertEqual(len(ep["turns"]), count)
            self.assertEqual(ep["approval"]["status"], "draft")
            self.assertEqual(ep["turns"][1]["turn_id"], "C021-T004")
            self.assertEqual(provenance["sources"]["jsonl"], sha(rows))
            for r, t in zip(rows.splitlines(), ep["turns"], strict=True):
                self.assertEqual(
                    (t["display_text"], t["spoken_text"]), (parse(r)["subtitle"], parse(r)["text"])
                )
                _, spans, _ = reading(t, {}, "physics")
                self.assertEqual(spans[-1]["display"][1], len(t["display_text"]))
                self.assertEqual(spans[-1]["spoken"][1], len(t["spoken_text"]))
            for bad_md, bad_rows, bad_txt in [
                (md, rows, txt.replace(b"[S1]", b"[S2]", 1)),
                (md, rows.replace("Hénon".encode(), b"XXX", 1), txt),
                (md, rows.replace(b'"S1"', b'"S2"', 1), txt),
            ]:
                with self.assertRaises(ValueError):
                    corpus_episode(version, bad_md, bad_rows, bad_txt)
