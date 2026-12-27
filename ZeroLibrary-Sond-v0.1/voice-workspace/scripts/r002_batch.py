"""One use only. A lightweight supervisor enforces shared-host limits for serial CPU workers."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from fetch_r002 import APPROVED, LOCAL, ROOT, approved_plan
from r002_common import (
    BATCH,
    GIB,
    LIMITS,
    OFFLINE,
    PRIVATE,
    accounting,
    checked_sources,
    now,
    verify_files,
)

from zero_voice.files import atomic, encode, load, require, sha


def cgroup():
    entry = next(
        s[3:] for s in Path("/proc/self/cgroup").read_text().splitlines() if s.startswith("0::")
    )
    return Path("/sys/fs/cgroup") / entry.lstrip("/")


def imposed(group):
    return {
        k: (group / k).read_text().strip()
        for k in ("memory.high", "memory.max", "memory.swap.max", "cpu.max", "cpu.weight")
    }


def validate_imposed(cur):
    for attr, cap in (("memory.high", "high_gib"), ("memory.max", "max_gib")):
        require(
            cur[attr] != "max" and 0 < int(cur[attr]) <= LIMITS[cap] * GIB, "missing memory limit"
        )
    require(cur["memory.swap.max"] == "0", "swap limit")
    q, period = cur["cpu.max"].split()
    require(q != "max" and 0 < int(q) * 100 <= LIMITS["cpu_percent"] * int(period), "CPU quota")
    require(int(cur["cpu.weight"]) <= 10, "background weights")


def snapshot(group, pid=None):
    def kb(path, key):
        return 1024 * int(
            next((s.split()[1] for s in path.read_text().splitlines() if s.startswith(key)), 0)
        )

    rss = 0
    if pid:
        try:
            rss = kb(Path("/proc") / str(pid) / "status", "VmRSS:")
        except (FileNotFoundError, ProcessLookupError):
            pass
    psi = {
        l.split()[0]: float(l.split()[1].split("=")[1])
        for l in Path("/proc/pressure/memory").read_text().splitlines()
    }
    return {
        "at": now(),
        "available": kb(Path("/proc/meminfo"), "MemAvailable:"),
        "psi_some_avg10": psi["some"],
        "psi_full_avg10": psi["full"],
        "worker_rss": rss,
        "group_current": int((group / "memory.current").read_text()),
        "group_peak": int((group / "memory.peak").read_text()),
    }


def stop_reason(s, initial=False):
    if s["available"] < LIMITS["start_free_gib" if initial else "stop_free_gib"] * GIB:
        return "MEM_AVAILABLE"
    if s["psi_some_avg10"] >= 1 or s["psi_full_avg10"] >= 0.1:
        return "MEM_PRESSURE"
    if s["worker_rss"] >= LIMITS["rss_stop_gib"] * GIB:
        return "RSS_LIMIT"
    return None


def reserve_batch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.mkdir(mode=0o700, exist_ok=False)
    (path / "private").mkdir(mode=0o700)


def monitor(worker, group, deadline, stage, report):
    with (PRIVATE / "memory.jsonl").open("ab", buffering=0) as f:
        while True:
            s = snapshot(group, worker.pid)
            s["stage"] = stage
            f.write(encode(s))
            report["min_available"] = min(s["available"], report["min_available"])
            report["sampled_worker_peak"] = max(s["worker_rss"], report["sampled_worker_peak"])
            report["group_peak"] = max(s["group_peak"], report["group_peak"])
            reason = stop_reason(s)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                reason = "TIMEOUT"
            if reason:
                raise RuntimeError(reason)
            code = worker.poll()
            if code is not None:
                if code != 0:
                    raise RuntimeError(f"{stage} exit {code}")
                return
            time.sleep(min(LIMITS["sample_seconds"], remaining))


def main():
    require(sys.argv[1:] == ["--execute-once"], "explicit execution only")
    require(not BATCH.exists(), "R002 already consumed, inspect private/batch.json")
    group = cgroup()
    cur = imposed(group)
    validate_imposed(cur)
    io_class = subprocess.check_output(["ionice"], text=True).strip()
    require(io_class == "idle", "idle IO priority required")
    require(os.nice(0) >= 10, "background priority required")
    plan = approved_plan()
    require(shutil.disk_usage(ROOT).free > plan["storage_cap_bytes"], "low disk")
    require(not stop_reason(snapshot(group), True), "insufficient memory headroom")
    sources = checked_sources(plan)
    assets = verify_files(plan)
    usage = accounting(plan)
    interface = load(LOCAL / "interface.json")
    require(
        interface["env"] == sha((ROOT / "requirements-vg.lock").read_bytes()),
        "interface environment",
    )
    layout = load(LOCAL / "headers.json")
    require(
        layout["env"] == interface["env"]
        and layout["requests"] == interface["requests"]
        and layout["tensor_headers"]["model"]["tensors"] == 343
        and layout["tensor_headers"]["codec"]["tensors"] == 1600,
        "header or input drift",
    )
    start_sample = snapshot(group)
    require(not stop_reason(start_sample, True), "insufficient memory headroom")
    reserve_batch(BATCH)
    atomic(PRIVATE / "plan.json", encode(plan))
    atomic(PRIVATE / "assets.json", encode(assets))
    atomic(PRIVATE / "code.json", encode(sources))
    snapshots = {}
    for name in (
        "scripts/r002_batch.py",
        "scripts/fetch_r002.py",
        "scripts/r002_worker.py",
        "scripts/r002_asr.py",
        "scripts/r002_common.py",
        "scripts/r002_review.py",
        "scripts/plan_casting.py",
        "scripts/check_smoke_asr.py",
        "scripts/fetch_assets.py",
        "src/zero_voice/files.py",
        "benchmarks/listening.html",
        "benchmarks/audition.json",
        "characters/shiori/VOICE_CARD.md",
        "characters/akari/VOICE_CARD.md",
        "requirements-vg.lock",
        "requirements-asr.lock",
        "state/R002.approval.json",
        "experiments/2026-12-23/R002.json",
        "state/local/r002/interface.json",
        "state/local/r002/headers.json",
        "scripts/verify_r002.py",
        "config/model_registry.json",
        "licenses/upstream.lock.json",
        "config/policy.json",
    ):
        data = (ROOT / name).read_bytes()
        snapshots[name] = sha(data)
        atomic(PRIVATE / "source" / name, data)
    atomic(PRIVATE / "source.json", encode(snapshots))
    report = {
        "request": "R002",
        "plan_sha256": APPROVED,
        "state": "RESERVED",
        "kind": "sandbox",
        "start": now(),
        "supervisor_pid": os.getpid(),
        "limits": LIMITS,
        "imposed": cur,
        "io_priority": io_class,
        "nice": os.nice(0),
        "initial": start_sample,
        "min_available": start_sample["available"],
        "sampled_worker_peak": 0,
        "group_peak": 0,
        "charge": usage,
        "publishable": False,
        "training_allowed": False,
        "paid": 0,
        "gpu_hours": 0,
        "upload": False,
        "human_review": None,
        "completed_stages": [],
    }
    dest = PRIVATE / "batch.json"
    atomic(dest, encode(report))
    start = time.monotonic()
    deadline = start + plan["total_wall_limit_seconds"]
    report["deadline_monotonic"] = deadline
    try:
        for stage, env, script in (
            ("SYNTHESIS", "vg", "r002_worker.py"),
            ("ASR", "asr", "r002_asr.py"),
        ):
            require(
                time.monotonic() < deadline and not stop_reason(snapshot(group)), "resource guard"
            )
            report["state"] = stage
            atomic(dest, encode(report))
            argv = [
                str(ROOT / (".venv-" + env) / "bin/python"),
                "-u",
                str(ROOT / "scripts" / script),
                "--worker",
            ]
            with (PRIVATE / (stage + ".log")).open("xb") as log:
                print(stage, now(), flush=True)
                worker = subprocess.Popen(
                    argv,
                    cwd=ROOT,
                    env={**os.environ, **OFFLINE},
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                try:
                    monitor(worker, group, deadline, stage, report)
                finally:
                    if worker.poll() is None:
                        worker.kill()
                    worker.wait()
            report["completed_stages"].append(
                {"name": stage, "wall_since_start": time.monotonic() - start}
            )
        report["state"] = "COMPLETE"
    except BaseException as exc:
        report["failed_stage"] = report["state"]
        report["state"] = "STOPPED"
        report["error"] = str(exc) or type(exc).__name__
        raise
    finally:
        report["wall_seconds"] = time.monotonic() - start
        report["end"] = now()
        report["memory_events"] = {
            k: int(v)
            for k, v in (x.split() for x in (group / "memory.events").read_text().splitlines())
        }
        atomic(dest, encode(report))
        print(report["state"], report["end"], round(report["wall_seconds"], 2), flush=True)


if __name__ == "__main__":
    main()
