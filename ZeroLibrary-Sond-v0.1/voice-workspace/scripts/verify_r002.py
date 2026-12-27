"""Reconstruct a compact receipt from R002. Verification never performs inference."""

import argparse
import base64
import io
import re
import wave

from check_smoke_asr import distance, normalize
from fetch_r002 import APPROVED, LOCAL, check, file_sha, storage
from r002_batch import validate_imposed
from r002_common import BATCH, PRIVATE, RATE, REPORT, accounting

from zero_voice.files import atomic, encode, inside, load, parse, require, sha


def wav_check(raw, frames):
    require(
        len(raw) == 44 + 2 * frames and raw[:4] == b"RIFF" and raw[36:40] == b"data",
        "WAV size/header",
    )
    with wave.open(io.BytesIO(raw), "rb") as w:
        require(
            (w.getsampwidth(), w.getframerate(), w.getnchannels(), w.getnframes())
            == (2, RATE, 1, frames),
            "wrong WAV format",
        )
        data = w.readframes(frames)
        require(frames > 0 and len(data) == 2 * frames and any(data), "silent or truncated WAV")


def run_check(plan, req, folder):
    row = load(folder / "run.json")
    require(
        row["run_id"] == folder.name
        and row["kind"] == "sandbox"
        and not row["publishable"]
        and not row["canonical"]
        and not row["training_allowed"]
        and row["reference"] is None,
        "candidate scope",
    )
    for name in (
        "speaker",
        "seed",
        "instruction_sha256",
        "card_sha256",
        "text_sha256",
        "text_id",
        "instruction_id",
    ):
        require(req[name] == row[name], "request drift: " + name)
    for name in ("model", "model_revision", "codec", "codec_revision", "files_sha256", "params"):
        require(plan[name] == row[name], "execution drift: " + name)
    require(
        sha(row["instruction"].encode()) == row["instruction_sha256"]
        and sha(row["text"].encode()) == row["text_sha256"]
        and row["device"] == "cpu"
        and row["env_sha256"] == file_sha(PRIVATE / "source/requirements-vg.lock"),
        "metadata",
    )
    audio = folder / "sandbox.wav"
    if "raw_sha256" in row:
        original = folder / "original.f32le"
        require(file_sha(original) == row["raw_sha256"], "original hash")
    if row["status"] != "WAV_VERIFIED":
        require(
            row["status"] in ("STARTED", "FAILED") and not audio.exists(), "failed WAV promoted"
        )
        return row, None
    data = audio.read_bytes()
    require(
        sha(data) == row["wav_sha256"]
        and (folder / "original.f32le").stat().st_size == 4 * row["frames"]
        and row["out_of_range"] == 0
        and 0 < row["peak"] < 1
        and row["seconds"] == row["frames"] / RATE,
        "WAV provenance",
    )
    wav_check(data, row["frames"])
    if not (folder / "asr.json").exists():
        return row, None
    asr = load(folder / "asr.json")
    ref, hyp = normalize(row["text"]), normalize(asr["raw_transcript"])
    edits = distance(ref, hyp)
    require(
        asr["wav_sha256"] == row["wav_sha256"]
        and asr["run_id"] == row["run_id"]
        and (ref, hyp, edits, edits / len(ref))
        == (asr["expected"], asr["observed"], asr["edits"], asr["cer"])
        and asr["result"] == ("MATCH" if ref == hyp else "REVIEW")
        and asr["adapter_sha256"] == file_sha(PRIVATE / "source/scripts/r002_asr.py")
        and asr["env_sha256"] == file_sha(PRIVATE / "source/requirements-asr.lock"),
        "bad transcript record",
    )
    return row, asr["result"]


def check_listening(results):
    folder = BATCH / "blind"
    mapping = load(PRIVATE / "key.json")
    require(
        {p.name for p in folder.iterdir()} == {"index.html"} | {code + ".wav" for code in mapping},
        "blind files",
    )
    require(sorted(v["run_id"] for v in mapping.values()) == sorted(results), "anonymous mapping")
    page = (folder / "index.html").read_bytes()
    markup = re.sub(rb"data:audio/wav;base64,[A-Za-z0-9+/=]+", b"embedded", page)
    require(
        page.count(b"<audio ") == len(mapping)
        and all(
            t not in markup
            for t in (b"R002-", b"seed", b"private/", b"VoiceGenerator", b"https:", b"http:")
        ),
        "page anonymity",
    )
    lufs = []
    for code, m in mapping.items():
        require(re.fullmatch(r"[A-Z][2-9][A-Z][2-9]", code), "bad blind identifier")
        row, status = results[m["run_id"]]
        require(
            status in ("MATCH", "REVIEW")
            and m["speaker"] == row["speaker"]
            and m["source_wav_sha256"] == row["wav_sha256"]
            and m["mode"] == ("audition" if status == "MATCH" else "listen_for_words"),
            "wrong anonymous status",
        )
        raw = (folder / (code + ".wav")).read_bytes()
        wav_check(raw, row["frames"])
        require(
            sha(raw) == m["copy_sha256"]
            and base64.b64encode(raw) in page
            and f'data-id="{code}"'.encode() in page
            and m["copy"]["oversampled_4x_peak_db"] < -1,
            "bad embedded copy",
        )
        lufs.append(m["copy"]["lufs"])
    require(max(lufs) - min(lufs) < 0.2, "loudness drift")
    return {"count": len(mapping), "page_sha256": sha(page), "spread_lu": max(lufs) - min(lufs)}


def rejected_diagnostic(results):
    folder = BATCH / "rejected"
    diag = load(folder / "diagnostic.json")
    row, status = results[diag["run_id"]]
    require(
        row["status"] == "FAILED"
        and status is None
        and not diag["eligible"]
        and not diag["publishable"]
        and diag["raw_sha256"] == row["raw_sha256"],
        "wrong diagnostic scope",
    )
    data = inside(folder, diag["wav"]).read_bytes()
    wav_check(data, row["frames"])
    page = (folder / "index.html").read_bytes()
    require(
        sha(data) == diag["wav_sha256"] and base64.b64encode(data) in page, "wrong diagnostic PCM"
    )
    gap = diag["quiet_spans_minus50dbfs"][0]
    require(
        (gap["end_exclusive"] - gap["first_frame"]) / RATE
        == row["longest_quiet_seconds"]
        == gap["duration_s"],
        "quiet period",
    )
    return {
        "status": "REJECTED",
        "eligible": False,
        "reason": row["error"],
        "seconds": row["seconds"],
        "raw_sha256": row["raw_sha256"],
        "pcm16_sha256": diag["wav_sha256"],
        "gap": gap,
        "asr": diag["result"],
        "asr_edits": diag["edits"],
        "qa_seconds": diag["seconds"],
        "process_peak_rss_bytes": row["process_peak_rss_bytes"],
        "page_sha256": sha(page),
    }


def collect(full=False):
    report = load(PRIVATE / "batch.json")
    plan = load(PRIVATE / "plan.json")
    snapshots = load(PRIVATE / "source.json")
    for name, digest in snapshots.items():
        require(
            file_sha(inside(PRIVATE / "source", name)) == digest, "batch source snapshot changed"
        )
    proposal = PRIVATE / "source/experiments/2026-12-23/R002.json"
    receipt = load(PRIVATE / "source/state/R002.approval.json")
    require(
        receipt["approved"]
        and APPROVED == receipt["plan_sha256"] == file_sha(proposal) == report["plan_sha256"]
        and load(proposal) == plan
        and not report["publishable"]
        and not report["training_allowed"]
        and report["state"] in ("COMPLETE", "STOPPED"),
        "batch receipt",
    )
    validate_imposed(report["imposed"])
    assets = load(PRIVATE / "assets.json")
    for a in assets:
        path = storage(a)
        require(path.is_file() and path.stat().st_size == a["size"], "missing local asset")
        if full or not a["name"].endswith(".safetensors"):
            check(path, a)
    require(
        sum(a["size"] for a in assets if a["name"].endswith(".safetensors"))
        == plan["weight_bytes"],
        "weight total",
    )
    costs = accounting(plan)
    for key, value in costs.items():
        if key != "allocated_bytes_main_paths":
            require(report["charge"][key] == value, "budget record drift")
    samples = [parse(x) for x in (PRIVATE / "memory.jsonl").read_bytes().splitlines()]
    require(
        samples
        and report["min_available"] == min(x["available"] for x in [*samples, report["initial"]])
        and report["group_peak"] == max(x["group_peak"] for x in samples)
        and report["sampled_worker_peak"] == max(x["worker_rss"] for x in samples),
        "memory record drift",
    )
    folders = sorted(p for p in PRIVATE.glob("R002-*") if p.is_dir())
    require(
        len(folders) <= len(plan["requests"])
        and [f.name for f in folders] == [f"R002-{i + 1:02d}" for i in range(len(folders))],
        "batch order",
    )
    results = {
        f.name: run_check(plan, req, f) for f, req in zip(folders, plan["requests"], strict=False)
    }
    passed = [row for row, status in results.values() if row["status"] == "WAV_VERIFIED"]
    complete = report["state"] == "COMPLETE"
    if complete:
        require(
            len(passed) == len(plan["requests"])
            and all(status for _, status in results.values())
            and report["wall_seconds"] <= plan["total_wall_limit_seconds"]
            and not report["memory_events"]["oom_kill"],
            "incomplete success",
        )
    blind = check_listening(results) if complete else None
    files = {str(p.relative_to(BATCH)): file_sha(p) for p in BATCH.rglob("*") if p.is_file()}
    return {
        "batch": "R002",
        "kind": "sandbox",
        "state": report["state"],
        "plan_sha256": APPROVED,
        "tree_manifest_sha256": sha(encode(files)),
        "file_count": len(files),
        "ledger_sha256": file_sha(LOCAL / "transfers.jsonl"),
        "weight_bytes": plan["weight_bytes"],
        "transfer_charged_bytes": costs["transfer_charged_bytes"],
        "ancillary_allowance_bytes": costs["ancillary_reserved_bytes_including_wheels_probe"],
        "attempts": len(folders),
        "not_started": len(plan["requests"]) - len(folders),
        "rejected_diagnostic": rejected_diagnostic(results)
        if (BATCH / "rejected").exists()
        else None,
        "verified_wavs": len(passed),
        "unique_wavs": len({r["wav_sha256"] for r in passed}),
        "strict_asr_matches": sum(status == "MATCH" for _, status in results.values()),
        "asr_review": sum(status == "REVIEW" for _, status in results.values()),
        "seconds_audio": sum(r["frames"] for r in passed) / RATE,
        "blind": blind,
        "wall_seconds": report["wall_seconds"],
        "memory_samples": len(samples),
        "min_available_bytes": report["min_available"],
        "worker_rss_sampled_peak": report["sampled_worker_peak"],
        "cgroup_peak_bytes": report["group_peak"],
        "memory_events": report["memory_events"],
        "gpu_hours": report["gpu_hours"],
        "payment": report["paid"],
        "upload": report["upload"],
        "canonical": False,
        "training_allowed": False,
        "publishable": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Hash 11.33 GB of weights as well.")
    parser.add_argument(
        "--seal", action="store_true", help="Write the first receipt after full verification."
    )
    args = parser.parse_args()
    result = collect(args.full or args.seal)
    path = REPORT / "evidence.json"
    if args.seal:
        require(not path.exists(), "sealed batch")
        atomic(path, encode(result))
    require(load(path) == result, "R002 receipt drift")
    print(
        "R002",
        result["state"],
        result["verified_wavs"],
        "eligible PCM files,",
        result["strict_asr_matches"],
        "candidate ASR matches, evidence checks passed. Weight checks:",
        "SHA256" if args.full or args.seal else "sizes only",
    )


if __name__ == "__main__":
    main()
