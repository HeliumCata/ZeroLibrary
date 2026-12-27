"""Screen the completed R002 samples after TTS exits. No prompt, no textual corrections."""

import io
import sys
import time
import wave
from pathlib import Path

from check_smoke_asr import distance, normalize
from fetch_assets import assets, verify
from r002_common import PRIVATE, RATE, environment, now, offline, require_worker

from zero_voice.files import atomic, encode, load, require, sha


def resample(raw):
    import numpy as np

    with wave.open(io.BytesIO(raw), "rb") as w:
        require(
            (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (RATE, 1, 2), "wrong format"
        )
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768
    require(x.size > 120, "short waveform")
    up = np.zeros(2 * len(x))
    up[::2] = x
    taps = np.sinc(0.30 * np.arange(-60, 61)) * np.hanning(121)
    return np.convolve(up, 2 * taps / taps.sum(), mode="same")[::3].astype("float32")


def run():
    plan = require_worker("ASR")
    env = environment("asr")
    from faster_whisper import WhisperModel

    p = verify("asr")["model.bin"].parent
    model = WhisperModel(
        str(p), device="cpu", compute_type="int8", cpu_threads=2, local_files_only=True
    )
    params = {
        "language": "zh",
        "beam_size": 5,
        "temperature": 0.0,
        "vad_filter": False,
        "condition_on_previous_text": False,
        "without_timestamps": True,
    }
    for i, req in enumerate(plan["requests"], 1):
        folder = PRIVATE / f"R002-{i:02d}"
        row = load(folder / "run.json")
        raw = (folder / "sandbox.wav").read_bytes()
        require(
            sha(raw) == row["wav_sha256"]
            and row["status"] == "WAV_VERIFIED"
            and sha(row["text"].encode()) == req["text_sha256"],
            "bad input",
        )
        start = time.monotonic()
        x = resample(raw)
        segments, _ = model.transcribe(x, **params)
        text = "".join(s.text for s in segments)
        ref, hyp = normalize(row["text"]), normalize(text)
        edits = distance(ref, hyp)
        report = {
            "run_id": row["run_id"],
            "timestamp": now(),
            "wav_sha256": sha(raw),
            "env_sha256": env,
            "input_f32_sha256": sha(x.tobytes()),
            "model_revision": assets("asr")[0]["revision"],
            "adapter_sha256": sha(Path(__file__).read_bytes()),
            "engine": "faster-whisper-small/CPU/int8",
            "params": params,
            "expected": ref,
            "observed": hyp,
            "edits": edits,
            "cer": edits / len(ref),
            "raw_transcript": text,
            "normalization": "NFC, drop whitespace and punctuation only",
            "asr_seconds": time.monotonic() - start,
            "result": "MATCH" if ref == hyp else "REVIEW",
            "human_review": None,
            "publishable": False,
        }
        atomic(folder / "asr.json", encode(report))
        print(row["run_id"], report["result"], edits, flush=True)


if __name__ == "__main__" and sys.argv[1:] == ["--worker"]:
    offline()
    run()
