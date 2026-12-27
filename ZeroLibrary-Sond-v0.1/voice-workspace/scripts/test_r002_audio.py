"""Test PCM, resampling and anonymous packaging in memory with a synthetic tone only."""

import base64
import unittest

import numpy as np
from diagnose_r002 import quiet_spans
from r002_asr import resample
from r002_common import RATE
from r002_review import match_copy, measurements, pitch, render
from r002_worker import gate, levels, pcm16_wav


class SignalTests(unittest.TestCase):
    def setUp(self):
        self.tone = np.sin(2 * np.pi * 200 * np.arange(RATE * 2) / RATE) * 0.2

    def test_reject_malformed_audio(self):
        gate(levels(self.tone))
        for x in (
            np.empty(0),
            np.zeros(RATE),
            np.array([np.inf]),
            np.array([np.nan]),
            self.tone.reshape(-1, 2),
            self.tone * 5.2,
        ):
            with self.assertRaises(ValueError):
                pcm16_wav(x)
            with self.assertRaises(ValueError):
                gate(levels(x))

    def test_quiet_interval_and_gate_boundary(self):
        start = self.tone[:RATE]
        x = np.concatenate([start, np.zeros(RATE * 2), start])
        gap = quiet_spans(x)[0]
        self.assertEqual(
            (gap["first_frame"], gap["end_exclusive"], gap["duration_s"]), (RATE, 3 * RATE, 2.0)
        )
        with self.assertRaisesRegex(ValueError, "extended silence"):
            gate(levels(x))
        gate(levels(np.concatenate([start, np.zeros(RATE * 2 - 480), start])))

    def test_unprompted_asr_resampling(self):
        y = resample(pcm16_wav(self.tone))
        self.assertEqual(len(y), 32000)
        self.assertAlmostEqual(float(np.max(y)), 0.2, places=3)
        self.assertAlmostEqual(pitch(self.tone)["p25_median_p75_hz"][1], 200, places=1)

    def test_direction_independent_loudness_and_embed(self):
        clips = []
        for amp in (0.2, 1.0):
            x = self.tone * amp
            wav, stats = match_copy(x, -23, measurements(x))
            self.assertAlmostEqual(stats["lufs"], -23, places=2)
            self.assertEqual(len(wav), 44 + 2 * len(x))
            clips.append(wav)
        page = render([("F5K8", "akari", "listen_for_words", clips[0])])
        self.assertIn(base64.b64encode(clips[0]), page)
        self.assertNotIn(b"seed", page)
        self.assertNotIn(b"private/", page)
        self.assertNotIn(b"R002-", page)
        self.assertNotIn(b"https:", page)
        self.assertNotIn("<option>保留".encode(), page)


if __name__ == "__main__":
    unittest.main()
