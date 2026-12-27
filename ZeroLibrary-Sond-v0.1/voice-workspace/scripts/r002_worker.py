"""Offline, vetted MOSS classes. --interface materializes no weights or speech."""

import importlib
import inspect
import io
import resource
import sys
import time
import types
import wave

from r002_common import (
    PRIVATE,
    RATE,
    ROOT,
    approved_plan,
    checked_sources,
    environment,
    inputs,
    model_dir,
    now,
    offline,
    require_worker,
    verify_files,
)

from zero_voice.files import atomic, encode, load, require, sha


def components(plan):
    """Allow relative imports only from the pinned code directories, outside HF's cache."""
    checked_sources(plan)
    for name, key in (("r002_vg", "model"), ("r002_codec", "codec")):
        pkg = types.ModuleType(name)
        pkg.__path__ = [str(ROOT / "state/local/upstream" / ("hf-" + plan[key].split("/")[-1]))]
        sys.modules[name] = pkg
    processor = importlib.import_module("r002_vg.processing_moss_tts").MossTTSDelayProcessor
    vg = importlib.import_module("r002_vg.modeling_moss_tts").MossTTSDelayModel
    codec = importlib.import_module(
        "r002_codec.modeling_moss_audio_tokenizer"
    ).MossAudioTokenizerModel
    require(vg.Processor is processor, "processor import failed")
    return vg, codec, processor


def prepare(processor, req):
    text, instruction = inputs(req)
    message = processor.build_user_message(text=text, instruction=instruction, normalize=False)
    require(
        not message["audio_codes_list"]
        and text in message["content"]
        and instruction in message["content"],
        "prompt changed",
    )
    batch = processor([[message]], mode="generation")
    ids = batch["input_ids"]
    require(
        ids.shape[0] == 1 and ids.shape[2] == 17 and ids.device.type == "cpu",
        "unexpected input shape",
    )
    return {k: batch[k] for k in ("input_ids", "attention_mask")}, sha(ids.numpy().tobytes())


def setup(plan, interface):
    import torch
    from transformers import Qwen2Tokenizer

    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    require(torch.version.cuda is None, "CPU build required")
    vg, codec, processor = components(plan)
    p = model_dir(plan, "model")
    c = model_dir(plan, "codec")
    tok = Qwen2Tokenizer.from_pretrained(str(p), local_files_only=True)
    kwargs = {
        k: v for k, v in plan["params"].items() if k not in ("dtype", "batch_size", "reference")
    }
    require(set(kwargs).issubset(inspect.signature(vg.generate).parameters), "generation arguments")
    if interface:
        with torch.device("meta"):
            model = vg(
                vg.config_class.from_pretrained(
                    str(p), local_files_only=True, attn_implementation="eager"
                )
            )
            dec = codec(codec.config_class.from_pretrained(str(c), local_files_only=True))
        require(
            all(t.is_meta for net in (model, dec) for t in net.parameters()),
            "unexpected allocations",
        )
    else:
        opts = {
            "local_files_only": True,
            "use_safetensors": True,
            "dtype": torch.float32,
            "attn_implementation": "eager",
            "output_loading_info": True,
        }

        def load_model(cls, path):
            obj, info = cls.from_pretrained(str(path), **opts)
            for key in ("missing_keys", "mismatched_keys", "unexpected_keys", "error_msgs"):
                require(not info.get(key), f"{cls.__name__} {key} {str(info.get(key))[:200]}")
            require(
                all(t.device.type == "cpu" and t.dtype == torch.float32 for t in obj.parameters()),
                "unexpected weight dtype",
            )
            print("loaded", cls.__name__, now(), flush=True)
            return obj.eval()

        model = load_model(vg, p)
        dec = load_model(codec, c)
    proc = processor(
        tokenizer=tok, audio_tokenizer=dec, model_config=model.config, normalize_inputs=False
    )
    require(proc.model_config.sampling_rate == dec.sampling_rate == RATE, "sample rate")
    return model, proc, kwargs


def interface_check():
    plan = approved_plan()
    verify_files(plan, weights=False)
    env = environment("vg")
    model, proc, kwargs = setup(plan, True)
    tables = {}
    if sys.argv[1:] == ["--headers"]:
        from safetensors import safe_open

        for key, net, dtype in (("model", model, "BF16"), ("codec", proc.audio_tokenizer, "F32")):
            actual = {}
            for path in model_dir(plan, key).glob("*.safetensors"):
                with safe_open(str(path), framework="pt", device="cpu") as f:
                    names = f.keys()
                    for name in names:
                        require(name not in actual, "duplicate tensor")
                        item = f.get_slice(name)
                        require(item.get_dtype() == dtype, "wrong on-disk dtype")
                        actual[name] = item.get_shape()
            expect = {name: list(t.shape) for name, t in net.state_dict().items()}
            require(actual == expect, key + " tensor layout")
            tables[key] = {
                "dtype": dtype,
                "tensors": len(actual),
                "shapes_sha256": sha(encode(actual)),
            }
    rows = []
    for req in plan["requests"][::3]:
        batch, key = prepare(proc, req)
        rows.append(
            {"speaker": req["speaker"], "shape": list(batch["input_ids"].shape), "ids_sha256": key}
        )
    print(
        encode(
            {
                "stage": "interface_only",
                "env": env,
                "tensor_headers": tables,
                "requests": rows,
                "params": kwargs,
                "parameter_counts": [
                    sum(t.numel() for t in net.parameters())
                    for net in (model, proc.audio_tokenizer)
                ],
            }
        ).decode(),
        end="",
    )


def pcm16_wav(samples):
    import numpy as np

    require(
        samples.ndim == 1
        and samples.size > 0
        and np.isfinite(samples).all()
        and np.abs(samples).max() < 1,
        "unsafe audio levels or shape",
    )
    pcm = np.rint(samples.astype(np.float64) * 32767).astype("<i2")
    require(pcm.any() and np.abs(pcm).max() < 32767, "silent or full-scale PCM")
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        w.writeframes(pcm.tobytes())
    raw = out.getvalue()
    with wave.open(io.BytesIO(raw), "rb") as w:
        require(
            w.getnframes() == len(pcm)
            and w.getframerate() == RATE
            and w.getsampwidth() == 2
            and w.getnchannels() == 1
            and w.readframes(len(pcm)) == pcm.tobytes(),
            "PCM round trip",
        )
    return raw


def levels(samples):
    import numpy as np

    require(
        samples.ndim == 1 and samples.size and np.isfinite(samples).all(),
        "empty or non-finite audio",
    )
    x = samples.astype(np.float64)
    peak = float(np.abs(x).max())
    frame = RATE // 50
    squares = x * x
    rms = np.sqrt(squares.mean())
    envelopes = np.sqrt(squares[: len(x) // frame * frame].reshape(-1, frame).mean(axis=1))
    active = np.flatnonzero(envelopes > 0.00316228)
    gaps = np.diff(np.r_[-1, active, len(envelopes)]) - 1
    return {
        "frames": len(x),
        "seconds": len(x) / RATE,
        "peak": peak,
        "out_of_range": int((np.abs(x) >= 1).sum()),
        "rms": float(rms),
        "dc": float(x.mean()),
        "active_20ms_blocks_above_minus50dbfs": len(active),
        "longest_quiet_seconds": float(max(gaps) / 50),
        "head_quiet_seconds": float(gaps[0] / 50),
        "tail_quiet_seconds": float(gaps[-1] / 50),
    }


def gate(stats):
    require(stats["out_of_range"] == 0 and stats["peak"] < 1, "out of range")
    require(stats["active_20ms_blocks_above_minus50dbfs"] > 0, "silence")
    require(stats["longest_quiet_seconds"] < 2, "extended silence in A01")
    require(1 <= stats["seconds"] <= 20.48, "unexpected A01 duration")


def run_one(i, req, model, proc, options, info):
    import torch

    start = time.monotonic()
    uid = f"R002-{i:02d}"
    folder = PRIVATE / uid
    folder.mkdir(mode=0o700)
    text, instruction = inputs(req)
    row = {
        **req,
        **info,
        "run_id": uid,
        "kind": "sandbox",
        "text": text,
        "instruction": instruction,
        "card_version": "draft-0.2",
        "reference": None,
        "start": now(),
        "sample_rate": RATE,
        "channels": 1,
        "publishable": False,
        "training_allowed": False,
        "canonical": False,
        "human_review": None,
        "status": "STARTED",
        "cost_paid": 0,
        "gpu_hours": 0,
        "controls": ["text", "instruction"],
        "unsupported": ["speaker_identity_lock", "word_alignment", "validated_direction"],
    }
    dest = folder / "run.json"
    atomic(dest, encode(row))
    try:
        batch, row["input_sha256"] = prepare(proc, req)
        records = load(PRIVATE / "source/state/local/r002/interface.json")["requests"]
        require(
            any(
                r["speaker"] == req["speaker"] and r["ids_sha256"] == row["input_sha256"]
                for r in records
            ),
            "token drift",
        )
        torch.manual_seed(req["seed"])
        generated = model.generate(**batch, **options)
        require(len(generated) == 1, "invalid generation count")
        prefix, token_ids = generated[0]
        row["new_tokens"] = len(token_ids) - int(prefix)
        row["tokens_sha256"] = sha(token_ids.cpu().numpy().tobytes())
        require(
            0 < row["new_tokens"] <= options["max_new_tokens"]
            and int(token_ids[-1, 0]) == model.config.im_end_token_id,
            "missing end token",
        )
        (message,) = proc.decode(generated)
        require(message is not None and len(message.audio_codes_list) == 1, "decode segment count")
        audio = message.audio_codes_list[0].detach().cpu().numpy().astype("<f4")
        raw = audio.tobytes()
        atomic(folder / "original.f32le", raw)
        row["raw_sha256"] = sha(raw)
        row.update(levels(audio))
        gate(row)
        wav = pcm16_wav(audio)
        atomic(folder / "sandbox.wav", wav)
        row.update(wav_sha256=sha(wav), status="WAV_VERIFIED", format="PCM16")
    except BaseException as exc:
        row.update(status="FAILED", error=str(exc) or type(exc).__name__)
        raise
    finally:
        row["wall_seconds"] = time.monotonic() - start
        row["end"] = now()
        row["process_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        if row.get("seconds"):
            row["rtf"] = row["wall_seconds"] / row["seconds"]
        atomic(dest, encode(row))
        print(uid, row["status"], round(row["wall_seconds"], 2), flush=True)


def run():
    plan = require_worker("SYNTHESIS")
    env = environment("vg")
    start = time.monotonic()
    import torch

    model, proc, kwargs = setup(plan, False)
    info = {
        k: plan[k]
        for k in ("model", "model_revision", "codec", "codec_revision", "files_sha256", "params")
    }
    info.update(
        env_sha256=env,
        license="apache-2.0 model and codec card metadata, internal research",
        load_seconds=time.monotonic() - start,
        device="cpu",
        num_threads=torch.get_num_threads(),
        interop_threads=torch.get_num_interop_threads(),
        attention="eager",
        normalize_inputs=False,
    )
    with torch.inference_mode():
        for i, req in enumerate(plan["requests"], 1):
            run_one(i, req, model, proc, kwargs, info)
            # Never advance past an invalid or incomplete native sample, including the first smoke.
            folder = PRIVATE / f"R002-{i:02d}"
            row = load(folder / "run.json")
            require(
                row["status"] == "WAV_VERIFIED"
                and sha((folder / "sandbox.wav").read_bytes()) == row["wav_sha256"],
                "smoke failed",
            )


if __name__ == "__main__":
    offline()
    if sys.argv[1:] in (["--interface"], ["--headers"]):
        interface_check()
    elif sys.argv[1:] == ["--worker"]:
        run()
    else:
        raise SystemExit("Use --interface for a non-generating check.")
