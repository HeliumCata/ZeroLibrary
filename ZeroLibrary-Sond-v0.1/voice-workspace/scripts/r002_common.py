"""Shared R002 provenance and offline checks. Never import a model as a side effect."""

import importlib.metadata
import os
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

from fetch_r002 import (
    APPROVED,
    LOCAL,
    RESERVE,
    ROOT,
    Downloader,
    approved_plan,
    check,
    expected,
    storage,
)

from zero_voice.files import inside, load, parse, require, sha

BATCH = ROOT / "runs/casting/R002"
PRIVATE = BATCH / "private"
REPORT = ROOT / "experiments/2026-12-23/r002"
GIB = 1024**3
RATE = 24000
OFFLINE = {
    "CUDA_VISIBLE_DEVICES": "",
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "HF_HUB_DISABLE_PROGRESS_BARS": "1",
    "HF_DEACTIVATE_ASYNC_LOAD": "1",
    "HF_ENABLE_PARALLEL_LOADING": "0",
    "TOKENIZERS_PARALLELISM": "false",
    "OMP_NUM_THREADS": "4",
    "MKL_NUM_THREADS": "4",
    "OPENBLAS_NUM_THREADS": "1",
    "MALLOC_ARENA_MAX": "2",
    "OMP_WAIT_POLICY": "PASSIVE",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PIP_NO_INDEX": "1",
    "PYTHONNOUSERSITE": "1",
    "HF_HOME": str(ROOT / "state/local/cache/hf"),
    "XDG_CACHE_HOME": str(ROOT / "state/local/cache"),
    "TMPDIR": str(ROOT / "state/local/tmp"),
}
LIMITS = {
    "start_free_gib": 44,
    "stop_free_gib": 24,
    "rss_stop_gib": 20,
    "high_gib": 19,
    "max_gib": 22,
    "cpu_percent": 400,
    "sample_seconds": 0.25,
}


def now():
    return datetime.now().astimezone().isoformat()


def offline():
    os.environ.update(OFFLINE)

    def deny_network(event, args):
        if event in ("socket.connect", "socket.sendto", "socket.getaddrinfo", "socket.bind"):
            raise PermissionError("offline R002")

    sys.addaudithook(deny_network)


def environment(name):
    path = ROOT / f"requirements-{name}.lock"
    for line in path.read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        package, version = line.split()[0].split("==")
        require(importlib.metadata.version(package) == version, f"{name} version drift: {package}")
    return sha(path.read_bytes())


def model_dir(plan, key):
    return inside(ROOT, Path("models") / plan[key] / plan[key + "_revision"])


def checked_sources(plan):
    result = {}
    for key, count in (("model", 5), ("codec", 3)):
        folder = inside(ROOT, "state/local/upstream/hf-" + plan[key].split("/")[-1])
        pinned = {
            inside(ROOT, i["path"]): i["sha256"]
            for i in load("licenses/upstream.lock.json")["evidence"]
            if i["path"].endswith(".py") and inside(ROOT, i["path"]).parent == folder
        }
        require(len(pinned) == count and set(folder.glob("*.py")) == set(pinned), "code set drift")
        for path, digest in pinned.items():
            require(
                path.is_file() and not path.is_symlink() and sha(path.read_bytes()) == digest,
                "source drift",
            )
            result[str(path.relative_to(ROOT))] = digest
    return result


def verify_files(plan, weights=True):
    assets = expected(plan)
    for a in assets:
        if weights or not a["name"].endswith(".safetensors"):
            check(storage(a), a)
    for key in ("model", "codec"):
        path = model_dir(plan, key)
        allowed = {a["name"] for a in assets if a["repo"] == plan[key]}
        found = {
            p.name
            for p in path.iterdir()
            if weights or not p.name.endswith((".staged", ".r002.part", ".safetensors"))
        }
        require(
            found
            == (allowed if weights else {s for s in allowed if not s.endswith(".safetensors")}),
            "unexpected model file",
        )
    return assets


def coverage(spans, length):
    position = 0
    for start, size in sorted(spans):
        require(start == position and size > 0, "transfer gap or overlap")
        position += size
    require(position == length, "transfer length")


def verify_ledger(downloads, assets):
    sizes = {a["repo"] + "/" + a["name"]: a["size"] for a in assets}
    spans = {k: [] for k in sizes}
    reservations = {}
    for line in downloads.journal.read_bytes().splitlines():
        e = parse(line)
        key = e["asset"]
        start, size = e["start"], e["length"]
        tag = (key, start, size)
        require(
            key in sizes and start >= 0 and size > 0 and start + size <= sizes[key],
            "unapproved asset",
        )
        if e["status"] == "reserved":
            require(e["charged"] == size, "invalid transfer charge")
            reservations[tag] = reservations.get(tag, 0) + 1
        else:
            require(
                e["status"] == "complete" and e["charged"] == 0 and reservations.get(tag, 0) > 0,
                "invalid transfer completion",
            )
            reservations[tag] -= 1
            spans[key].append((start, size))
    for (name, offset), n in downloads.prefixes.items():
        (key,) = [k for k in sizes if k.endswith("/" + name)]
        spans[key].append((offset, n))
    for key, segments in spans.items():
        coverage(segments, sizes[key])


def accounting(plan):
    downloads = Downloader(plan)
    verify_ledger(downloads, expected(plan))
    charge = downloads.spent
    wheels = sum(p.stat().st_size for p in (LOCAL / "wheels").glob("*.whl"))
    probe = (LOCAL / "probe.bin").stat().st_size
    require(
        0 < wheels
        and wheels + probe <= RESERVE
        and charge + RESERVE <= plan["extra_download_cap_bytes"],
        "download ceiling",
    )
    locations = [LOCAL, ROOT / ".venv-vg", BATCH, REPORT] + [
        model_dir(plan, k) for k in ("model", "codec")
    ]
    disk = sum(p.lstat().st_blocks * 512 for d in locations for p in d.rglob("*"))
    require(disk + GIB < plan["storage_cap_bytes"], "storage ceiling with workspace margin")
    return {
        "transfer_charged_bytes": charge,
        "gross_reserved_bytes": charge + downloads.released,
        "released_zero_write_reservations": downloads.released,
        "resumed_prefix_bytes": sum(downloads.prefixes.values()),
        "wheel_bytes": wheels,
        "probe_bytes": probe,
        "ancillary_reserved_bytes_including_wheels_probe": RESERVE,
        "download_cap_bytes": plan["extra_download_cap_bytes"],
        "allocated_bytes_main_paths": disk,
        "storage_margin_bytes": GIB,
        "storage_cap_bytes": plan["storage_cap_bytes"],
    }


def inputs(req):
    (text,) = [
        s["text"]
        for s in load("benchmarks/audition.json")["shared"]
        if s["id"] == req["text_id"] == "A01"
    ]
    path = inside(ROOT, "characters/" + req["speaker"] + "/VOICE_CARD.md")
    card = path.read_bytes()
    (instruction,) = [s[2:] for s in card.decode().splitlines() if s.startswith("> ")]
    require(
        sha(card) == req["card_sha256"]
        and sha(text.encode()) == req["text_sha256"]
        and sha(instruction.encode()) == req["instruction_sha256"],
        "input drift",
    )
    return text, instruction


def require_worker(stage):
    """A worker must be the one scheduled by the live, single-use supervisor."""
    p = load(PRIVATE / "batch.json")
    require(
        p["state"] == stage
        and p["supervisor_pid"] == os.getppid()
        and p["plan_sha256"] == APPROVED
        and p["limits"] == LIMITS,
        "inactive batch",
    )
    remaining = p["deadline_monotonic"] - time.monotonic()
    require(0 < remaining <= 600, "inactive deadline")
    signal.setitimer(signal.ITIMER_REAL, remaining)
    with (PRIVATE / (stage + ".started")).open("x") as marker:
        marker.write(now())
    return approved_plan()
