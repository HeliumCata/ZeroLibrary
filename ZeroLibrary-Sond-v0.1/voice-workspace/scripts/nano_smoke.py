"""CPU-only unconditioned Nano ONNX smoke, no reference speech, role selection or export."""

import argparse
import json
import os
import resource
import signal
import sys
import time
import uuid
import wave
from datetime import UTC, datetime
from pathlib import Path

from check_sources import read_source
from fetch_assets import ROOT, assets, sha, verify

sys.path.insert(0, str(ROOT / "src"))
from zero_voice.files import atomic, encode, inside, load, parse, require
from zero_voice.files import sha as digest

ORIGINAL = "今天晚上，我们一起看一看这张图。"
CASES = ("original", "C021-T035", "C021-T004", "C021-T037")
MAX_FRAMES = 150
THREADS = 4


def utterance(case):
    if case == "original":
        return ORIGINAL, "sandbox-1", digest(ORIGINAL.encode())
    data = read_source("ZeroLibrary-Corpus-v0.1/reviews/C021-v2-re.jsonl")
    (turn,) = [row for row in map(parse, data.splitlines()) if row["turn_id"] == case]
    return turn["text"], "C021-v2-re/REVIEW", digest(data)


def prompt(tokenizer, text):
    # HF Nano prompting.py continuation protocol, segmented SentencePiece calls matter.
    blocks = [
        4,
        "user\n",
        "<user_inst>\n- Reference(s):\n",
        "None",
        (
            "\n- Instruction:\nNone\n- Tokens:\nNone\n- Quality:\nNone\n- Sound Event:\nNone\n"
            "- Ambient Sound:\nNone\n- Language:\nNone\n- Text:\n"
        ),
        text,
        "\n</user_inst>",
        5,
        "\n",
        4,
        "assistant\n",
        6,
    ]
    return [
        i
        for block in blocks
        for i in ([block] if isinstance(block, int) else tokenizer.encode(block))
    ]


def infer(text, seed, stats):
    import numpy as np
    import onnxruntime as ort
    import sentencepiece as spm

    paths = verify("nano")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = THREADS
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")

    def graph(name):
        return ort.InferenceSession(
            str(paths[name + ".onnx"]), sess_options=opts, providers=["CPUExecutionProvider"]
        )

    t0 = time.monotonic()
    prefill = graph("moss_tts_prefill")
    step = graph("moss_tts_decode_step")
    sample = graph("moss_tts_local_fixed_sampled_frame")
    decode = graph("moss_audio_tokenizer_decode_full")
    tokenizer = spm.SentencePieceProcessor(model_file=str(paths["tokenizer.model"]))
    stats.update(
        load_seconds=time.monotonic() - t0,
        providers=step.get_providers(),
        runtime=ort.__version__,
        numpy=np.__version__,
        sentencepiece=spm.__version__,
    )
    t0 = time.monotonic()
    tokens = prompt(tokenizer, text)
    ids = np.full((1, len(tokens), 17), 1024, dtype=np.int32)
    ids[0, :, 0] = tokens
    rng = np.random.default_rng(seed)
    seen = np.zeros((1, 16, 1024), dtype=np.int32)
    frames = []
    hidden, *kv = prefill.run(
        None, {"input_ids": ids, "attention_mask": np.ones(ids.shape[:2], np.int32)}
    )
    kv_keys = [node.name for node in step.get_inputs()][2:]
    for i in range(MAX_FRAMES):
        draws = np.minimum(rng.random(17), 0.99999994).astype(np.float32)
        more, frame = sample.run(
            ["should_continue", "frame_token_ids"],
            {
                "global_hidden": hidden[:, -1, :],
                "repetition_seen_mask": seen,
                "assistant_random_u": draws[:1],
                "audio_random_u": draws[None, 1:],
            },
        )
        if not more.item():
            break
        require(np.all((0 <= frame) & (frame < 1024)), "invalid codec index")
        seen[0, np.arange(16), frame[0]] = 1
        frames.append(frame[0].tolist())
        if len(frames) >= 10 and all(x == frames[-1] for x in frames[-10:]):
            raise ValueError("REPETITION")
        hidden, *kv = step.run(
            None,
            dict(
                input_ids=np.array([[[9] + frames[-1]]], np.int32),
                past_valid_lengths=np.array([len(tokens) + i], np.int32),
                **dict(zip(kv_keys, kv, strict=True)),
            ),
        )
    else:
        raise ValueError("max frames reached without EOS")
    require(frames, "no audio tokens")
    stats["lm_seconds"] = time.monotonic() - t0
    t0 = time.monotonic()
    audio, lengths = decode.run(
        ["audio", "audio_lengths"],
        {
            "audio_codes": np.array([frames], np.int32),
            "audio_code_lengths": np.array([len(frames)], np.int32),
        },
    )
    n = int(lengths.item())
    samples = audio[0, :, :n].T
    require(n == len(frames) * 3840 and samples.shape == (n, 2), "DECODE_ERROR: shape")
    require(np.isfinite(samples).all() and samples.any(), "DECODE_ERROR: silent/nonfinite")
    stats.update(
        codec_seconds=time.monotonic() - t0,
        audio_tokens=len(frames),
        peak_abs=float(np.abs(samples).max()),
        rms=float(np.sqrt(np.mean(samples**2))),
        out_of_range_samples=int(np.count_nonzero(np.abs(samples) > 1)),
        frames=n,
        sample_rate_hz=48000,
        channels=2,
        produced_seconds=n / 48000,
    )
    if stats["out_of_range_samples"]:
        raise ValueError("DECODE_ERROR: clipping before PCM")
    return np.rint(samples * 32767).astype("<i2").tobytes()


def timeout_handler(*_):
    raise TimeoutError("TIMEOUT")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, default="original")
    parser.add_argument("--seed", type=int, default=1223)
    args = parser.parse_args()
    wall = time.monotonic()
    signal.signal(signal.SIGALRM, timeout_handler)
    limit = load("config/policy.json")["max_smoke_seconds_per_run"]
    require(0 < limit <= 600, "invalid smoke budget")
    signal.alarm(limit)
    text, revision, source_hash = utterance(args.case)
    run_id = "nano-" + uuid.uuid4().hex
    folder = inside(ROOT, "runs/sandbox/" + run_id)
    folder.mkdir(parents=True, mode=0o700)
    revisions = {a["repo"]: a["revision"] for a in assets("nano")}
    stats = {
        "task": "nano-onnx-no-reference",
        "run_id": run_id,
        "case": args.case,
        "text": text,
        "seed": args.seed,
        "timestamp": datetime.now(UTC).isoformat(),
        "git_revision": None,
        "adapter_sha256": sha(Path(__file__)),
        "ref_sha256": None,
        "model_revision": revisions["OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX"],
        "codec_revision": revisions["OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX"],
        "asset_lock_sha256": sha(ROOT / "config/nano.assets.json"),
        "license": "licenses/AUDIT.md",
        "dataset_revision": revision,
        "script_sha256": source_hash,
        "text_sha256": digest(text.encode()),
        "backend": "ONNX Runtime/CPU",
        "env": sha(ROOT / "requirements-nano.lock"),
        "device": "cpu",
        "params": {
            "intra_threads": THREADS,
            "max_frames": MAX_FRAMES,
            "sampler": "local_fixed_sampled_frame",
            "text_temperature": 1.0,
            "text_top_p": 1.0,
            "text_top_k": 50,
            "audio_temperature": 0.8,
            "audio_top_p": 0.95,
            "audio_top_k": 25,
            "audio_repetition_penalty": 1.2,
            "rng": "numpy.PCG64",
        },
        "gpu_count": 0,
        "peak_vram_bytes": None,
        "billed_gpu_hours": 0,
        "cost": 0,
        "cost_currency": "USD",
        "limitations": "No human listening. No character identity, training, publication or billable service. Electricity unmetered.",
        "kind": "sandbox",
        "publishable": False,
        "training_allowed": False,
        "status": "FAILED",
        "failure_count": 1,
    }
    try:
        pcm = infer(text, args.seed, stats)
        temp = folder / "output.wav.part"
        with wave.open(str(temp), "wb") as fp:
            fp.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
            fp.writeframes(pcm)
        with wave.open(str(temp), "rb") as fp:
            require(
                (fp.getnframes(), fp.getframerate(), fp.getnchannels(), fp.getsampwidth())
                == (stats["frames"], 48000, 2, 2)
                and fp.readframes(stats["frames"]) == pcm,
                "WAV mismatch",
            )
        audio = folder / "sandbox.wav"
        os.rename(temp, audio)
        stats.update(
            status="WAV_VERIFIED",
            claim_status="demonstrated",
            failure_count=0,
            result_paths=[audio.name],
            wav_sha256=sha(audio),
            text_check="pending",
        )
        stats["rtf_inference"] = (stats["lm_seconds"] + stats["codec_seconds"]) / stats[
            "produced_seconds"
        ]
    except Exception as exc:
        stats.update(error=f"{type(exc).__name__}: {exc}", claim_status="unknown")
        raise
    finally:
        signal.alarm(0)
        stats.update(
            wall_seconds=time.monotonic() - wall,
            peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        )
        atomic(folder / "run.json", encode(stats))
        print(
            json.dumps(
                {
                    k: stats[k]
                    for k in (
                        "run_id",
                        "case",
                        "status",
                        "wall_seconds",
                        "produced_seconds",
                        "rtf_inference",
                        "peak_process_rss_bytes",
                        "wav_sha256",
                        "error",
                    )
                    if k in stats
                }
            )
        )


if __name__ == "__main__":
    main()
