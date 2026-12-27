"""Independent audit of the already-rejected first take. No TTS, clipping, cuts or approval."""

import math
import resource
import sys
import time
from pathlib import Path

from check_smoke_asr import distance, normalize
from fetch_assets import assets, verify
from r002_asr import resample
from r002_common import BATCH, PRIVATE, RATE, environment, now, offline
from r002_worker import levels, pcm16_wav

from zero_voice.files import atomic, encode, load, require, sha

OUT = BATCH / "rejected"
NAME = "R002-01-untrimmed.wav"


def quiet_spans(x, threshold=-50.0):
    """Whole 20 ms blocks at or below the specified RMS in dBFS."""
    import numpy as np

    frame = RATE // 50
    blocks = x[: len(x) // frame * frame].astype(np.float64).reshape(-1, frame)
    rms = np.sqrt((blocks * blocks).mean(axis=1))
    low = rms <= 10 ** (threshold / 20)
    edges = np.flatnonzero(np.diff(np.r_[False, low, False]))
    spans = []
    for a, b in edges.reshape(-1, 2):
        energy = math.sqrt(float((blocks[a:b] ** 2).mean()))
        spans.append(
            {
                "first_frame": int(a) * frame,
                "end_exclusive": int(b) * frame,
                "start_s": int(a) / 50,
                "end_s": int(b) / 50,
                "duration_s": int(b - a) / 50,
                "rms_dbfs": 20 * math.log10(energy) if energy else None,
            }
        )
    return sorted(spans, key=lambda s: -s["duration_s"])


def original():
    import numpy as np

    run = PRIVATE / "R002-01"
    b = load(PRIVATE / "batch.json")
    row = load(run / "run.json")
    data = (run / "original.f32le").read_bytes()
    require(
        b["state"] == "STOPPED"
        and row["status"] == "FAILED"
        and row["error"] == "extended silence in A01"
        and row["raw_sha256"] == sha(data)
        and not (run / "sandbox.wav").exists(),
        "diagnostics unavailable",
    )
    x = np.frombuffer(data, "<f4")
    stats = levels(x)
    # The two locked NumPy builds differ by one binary64 ULP in the RMS reduction.
    # Keep source bytes, every decision field and every other statistic exact.
    require(abs(row["rms"] - stats.pop("rms")) <= math.ulp(row["rms"]), "RMS drift")
    require(all(row[k] == v for k, v in stats.items()), "signal stats drift")
    return row, x


def analyze():
    started = time.monotonic()
    offline()
    require(not OUT.exists(), "diagnostic already recorded")
    row, x = original()
    wav = pcm16_wav(x)
    a = resample(wav)
    spans = quiet_spans(x)
    require(spans and spans[0]["duration_s"] == row["longest_quiet_seconds"], "quiet span mismatch")
    from faster_whisper import WhisperModel

    paths = verify("asr")
    model = WhisperModel(
        str(paths["model.bin"].parent),
        device="cpu",
        compute_type="int8",
        cpu_threads=2,
        local_files_only=True,
    )
    params = {
        "language": "zh",
        "beam_size": 5,
        "temperature": 0.0,
        "vad_filter": False,
        "condition_on_previous_text": False,
        "without_timestamps": True,
    }
    segments, _ = model.transcribe(a, **params)
    heard = "".join(segment.text for segment in segments)
    ref, hyp = normalize(row["text"]), normalize(heard)
    edits = distance(ref, hyp)
    report = {
        "kind": "rejected_diagnostic",
        "run_id": row["run_id"],
        "at": now(),
        "raw_sha256": row["raw_sha256"],
        "wav_sha256": sha(wav),
        "wav": NAME,
        "duration_s": row["seconds"],
        "copied_frames": len(x),
        "conversion": "original float32 LE to PCM16, round(x*32767), all samples, no gain or cuts",
        "note": "Unchanged rejection. No ranking, reference, training or release.",
        "quiet_spans_minus50dbfs": spans,
        "sensitivity_max_quiet_s": {
            str(t): max((s["duration_s"] for s in quiet_spans(x, t)), default=0)
            for t in (-40, -45, -50, -55, -60)
        },
        "asr_model": assets("asr")[0]["revision"],
        "env_sha256": environment("asr"),
        "adapter_sha256": sha(Path(__file__).read_bytes()),
        "input_f32_sha256": sha(a.tobytes()),
        "params": params,
        "raw_transcript": heard,
        "expected": ref,
        "observed": hyp,
        "edits": edits,
        "cer": edits / len(ref),
        "result": "MATCH" if not edits else "REVIEW",
        "publishable": False,
        "training_allowed": False,
        "eligible": False,
        "rss_peak_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "seconds": time.monotonic() - started,
    }
    OUT.mkdir(mode=0o700)
    atomic(OUT / NAME, wav)
    atomic(OUT / "diagnose_r002.py", Path(__file__).read_bytes())
    atomic(OUT / "diagnostic.json", encode(report))
    print(
        {
            k: report[k]
            for k in (
                "duration_s",
                "sensitivity_max_quiet_s",
                "raw_transcript",
                "edits",
                "result",
                "seconds",
                "rss_peak_bytes",
            )
        }
    )
    print(spans[0])


def check():
    report = load(OUT / "diagnostic.json")
    row, x = original()
    wav = (OUT / NAME).read_bytes()
    require(
        wav == pcm16_wav(x)
        and sha(wav) == report["wav_sha256"]
        and sha(resample(wav).tobytes()) == report["input_f32_sha256"]
        and sha((OUT / "diagnose_r002.py").read_bytes()) == report["adapter_sha256"]
        and quiet_spans(x) == report["quiet_spans_minus50dbfs"]
        and row["raw_sha256"] == report["raw_sha256"],
        "diagnostic signal mismatch",
    )
    ref, hyp = normalize(row["text"]), normalize(report["raw_transcript"])
    require(
        (ref, hyp, distance(ref, hyp)) == (report["expected"], report["observed"], report["edits"])
        and report["result"] == ("MATCH" if ref == hyp else "REVIEW")
        and report["eligible"] is False
        and report["publishable"] is False
        and report["training_allowed"] is False,
        "diagnostic decision drift",
    )
    print("Rejected diagnostic PCM, silence, ASR input and report verified.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--diagnose-once"]:
        analyze()
    elif sys.argv[1:] == ["--check"]:
        check()
    else:
        raise SystemExit("Use --check to verify existing evidence.")
