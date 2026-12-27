"""Recompute local evidence summaries. Never invokes inference or grants permissions."""

import argparse
import sys
import wave

from check_smoke_asr import distance, normalize
from check_sources import ROOT

sys.path.insert(0, str(ROOT / "src"))
from zero_voice.contracts import check_manifest
from zero_voice.files import inside, load, parse, require, sha


def summary(relative, asr_file=None):
    folder = inside(ROOT / "runs", relative)
    data = inside(folder, "run.json").read_bytes()
    m = parse(data)
    require(folder.name == m["run_id"] and not m["publishable"], "bad run identity or permission")
    row = {"folder": relative, "status": m["status"], "run_sha256": sha(data)}
    if m.get("artifact_kind") == "fixture":

        def verified(name, key):
            raw = inside(folder, name).read_bytes()
            require(sha(raw) == m[key], "changed " + name)
            return parse(raw)

        ep = verified("episode.json", "script_sha256")
        plan = verified("plan.json", "plan_sha256")
        out = verified("manifest.json", "manifest_sha256")
        check_manifest(ep, out, m["script_sha256"])
        require(
            plan["script_sha256"] == m["script_sha256"] and plan["run_id"] == m["run_id"],
            "plan mismatch",
        )
        for t, p in zip(out["turns"], plan["turns"], strict=True):
            require(
                all(t[k] == p[k] for k in ("spoken_text", "turn_id", "controls")), "plan vs turn"
            )
        if ep["episode_id"] == "C021":
            src = inside(folder, "source-map.json").read_bytes()
            require(
                sha(inside(folder, "source.jsonl").read_bytes()) == parse(src)["sources"]["jsonl"],
                "JSONL",
            )
            row["source_map_sha256"] = sha(src)
        return dict(
            row,
            **{
                k: m[k]
                for k in ("hits", "misses", "script_sha256", "plan_sha256", "manifest_sha256")
            },
        )
    require(
        m["kind"] == "sandbox"
        and not m["training_allowed"]
        and sha(m["text"].encode()) == m["text_sha256"],
        "sandbox",
    )
    row.update(
        {
            k: m[k]
            for k in (
                "case",
                "seed",
                "wall_seconds",
                "load_seconds",
                "peak_process_rss_bytes",
                "peak_abs",
                "out_of_range_samples",
                "error",
                "rtf_inference",
                "wav_sha256",
                "model_revision",
                "codec_revision",
                "text_sha256",
            )
            if k in m
        }
    )
    if m["status"] == "FAILED":
        require(m.get("error") and not (folder / "sandbox.wav").exists(), "failed result promoted")
        row["decoded_rejected_seconds"] = m.get("produced_seconds")
        return row
    audio = inside(folder, "sandbox.wav")
    require(
        m["status"] == "WAV_VERIFIED" and sha(audio.read_bytes()) == m["wav_sha256"], "wrong WAV"
    )
    with wave.open(str(audio), "rb") as wav:
        require(
            (wav.getnframes(), wav.getframerate(), wav.getnchannels(), wav.getsampwidth())
            == (m["frames"], 48000, 2, 2),
            "wrong native format",
        )
        pcm = wav.readframes(m["frames"])
        require(len(pcm) == 4 * m["frames"] and any(pcm), "empty or truncated audio")
    if not asr_file:
        (asr_path,) = folder.glob("asr-*.json")
        asr_file = asr_path.name
    raw = inside(folder, asr_file).read_bytes()
    a = parse(raw)
    ref, hyp = normalize(m["text"]), normalize(a["raw_transcript"])
    require(
        a["wav_sha256"] == m["wav_sha256"]
        and a["run_id"] == m["run_id"]
        and a["edits"] == distance(ref, hyp)
        and a["expected"] == ref
        and a["observed"] == hyp
        and a["result"] == ("MATCH" if ref == hyp else "REVIEW"),
        "ASR mismatch",
    )
    return dict(
        row,
        produced_seconds=m["produced_seconds"],
        asr=asr_file,
        asr_sha256=sha(raw),
        screen=a["result"],
        edits=a["edits"],
        cer=a["edits"] / len(ref),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", nargs="?", default="experiments/2026-12-23/evidence.json")
    rows = load(parser.parse_args().evidence)
    require(rows and len({r["folder"] for r in rows}) == len(rows), "empty or duplicate evidence")
    for row in rows:
        require(summary(row["folder"], row.get("asr")) == row, "changed evidence " + row["folder"])
    print("Verified", len(rows), "records including rejected outputs. No release permission.")
