"""Screen generated speech offline, without any transcript prompt or automatic approval."""

import argparse
import json
import os
import re
import resource
import sys
import time
import unicodedata
import wave
from datetime import UTC, datetime
from pathlib import Path

from fetch_assets import ROOT, assets, sha, verify

sys.path.insert(0, str(ROOT / "src"))
from zero_voice.files import atomic, encode, inside, parse, require

os.environ.update(
    HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", HF_HOME=str(ROOT / "state/local/cache/hf")
)


def normalize(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFC", text)
        if not c.isspace() and not unicodedata.category(c).startswith("P")
    )


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(row[j] + 1, nxt[-1] + 1, row[j - 1] + (x != y)))
        row = nxt
    return row[-1]


def mono16(path):
    """Downmix native PCM16. Low-pass with a symmetric FIR before decimation."""
    import numpy as np

    with wave.open(str(path), "rb") as wav:
        require(
            (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (48000, 2, 2),
            "PCM format",
        )
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    mono = samples.reshape(-1, 2).mean(axis=1) / 32768
    taps = np.sinc(0.30 * np.arange(-60, 61)) * np.hanning(121)
    return np.convolve(mono, taps / taps.sum(), mode="same")[::3].astype("float32")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args()
    from faster_whisper import WhisperModel

    paths = verify("asr")
    start = time.monotonic()
    model = WhisperModel(
        str(paths["model.bin"].parent),
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
        local_files_only=True,
    )
    load_time = time.monotonic() - start
    for run_id in args.ids:
        require(re.fullmatch(r"nano-[a-f0-9]{32}", run_id), "invalid run")
        folder = inside(ROOT, "runs/sandbox/" + run_id)
        audio = inside(folder, "sandbox.wav")
        run = parse(inside(folder, "run.json").read_bytes())
        require(
            run["status"] == "WAV_VERIFIED"
            and run["kind"] == "sandbox"
            and run["wav_sha256"] == sha(audio)
            and run["run_id"] == run_id,
            "WAV provenance",
        )
        t0 = time.monotonic()
        params = {
            "language": "zh",
            "beam_size": 5,
            "temperature": 0.0,
            "vad_filter": False,
            "condition_on_previous_text": False,
            "without_timestamps": True,
        }
        segments, _ = model.transcribe(mono16(audio), **params)
        heard = "".join(s.text for s in segments)
        ref, hyp = normalize(run["text"]), normalize(heard)
        edits = distance(ref, hyp)
        report = {
            "run_id": run_id,
            "timestamp": datetime.now(UTC).isoformat(),
            "wav_sha256": run["wav_sha256"],
            "engine": "faster-whisper-small/CPU/int8",
            "params": params,
            "model_revision": assets("asr")[0]["revision"],
            "lock_sha256": sha(ROOT / "requirements-asr.lock"),
            "adapter_sha256": sha(Path(__file__)),
            "raw_transcript": heard,
            "expected": ref,
            "observed": hyp,
            "normalization": "NFC; drop whitespace and punctuation only",
            "edits": edits,
            "cer": edits / len(ref),
            "load_seconds": load_time,
            "asr_seconds": time.monotonic() - t0,
            "peak_process_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "result": "MATCH" if ref == hyp else "REVIEW",
            "human_review": None,
            "publishable": False,
        }
        out = folder / f"asr-{time.time_ns()}.json"
        atomic(out, encode(report))
        print(
            json.dumps(
                [run_id, run["case"], ref, heard, report["result"], edits, report["cer"]],
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
