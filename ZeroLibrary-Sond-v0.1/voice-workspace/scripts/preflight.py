#!/usr/bin/env python3
"""Read-only host probe; no downloads, no driver changes, no network."""

import argparse
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def command(args):
    if not shutil.which(args[0]):
        return {"status": "missing", "stdout": None}
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=8, check=False)
        return {
            "status": "ok" if p.returncode == 0 else "failed",
            "stdout": p.stdout.strip() or None,
            "returncode": p.returncode,
            "error": p.stderr.strip()[:400] or None,
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "unavailable", "error": str(exc), "stdout": None}


def memory_bytes():
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        if sys.platform == "darwin":
            out = command(["sysctl", "-n", "hw.memsize"])
            try:
                return int(out.get("stdout") or "")
            except ValueError:
                pass
        elif os.name == "nt":
            out = command(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory",
                ]
            )
            try:
                return int(out.get("stdout") or "")
            except ValueError:
                pass
        return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, help="Write profile JSON (within workspace only)")
    p.add_argument(
        "--probe-torch",
        action="store_true",
        help="Optional isolated torch probe; may initialize CUDA",
    )
    args = p.parse_args()
    root = Path(__file__).resolve().parents[1]
    disk = shutil.disk_usage(root)
    gpu = command(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.free,driver_version",
            "--format=csv,noheader,nounits",
        ]
    )
    profile = {
        "timestamp_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "os": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "logical_cpu_count": os.cpu_count(),
        "ram_total_bytes": memory_bytes(),
        "workspace_disk_total_bytes": disk.total,
        "workspace_disk_free_bytes": disk.free,
        "nvidia_smi_query_mib": gpu,
        "git": command(["git", "--version"]),
        "ffmpeg": command(["ffmpeg", "-version"]),
        "ffprobe": command(["ffprobe", "-version"]),
        "torch": {"status": "not_probed"},
        "notes": "Host facts only; no model fit, throughput, or GPU memory peak measured.",
    }
    if args.probe_torch:
        profile["torch"] = command(
            [
                sys.executable,
                "-c",
                "import torch,json; print(json.dumps({'torch':torch.__version__,'cuda_build':torch.version.cuda,'cuda_available':torch.cuda.is_available(),'mps_available':bool(hasattr(torch.backends,'mps') and torch.backends.mps.is_available())}))",
            ]
        )
    if sys.platform.startswith("linux"):
        cpu_info = Path("/proc/cpuinfo").read_text()
        profile["cpu_model"] = next(
            (
                line.split(":", 1)[1].strip()
                for line in cpu_info.splitlines()
                if line.startswith("model name")
            ),
            None,
        )
        profile["ram_available_bytes"] = next(
            (
                int(line.split()[1]) * 1024
                for line in Path("/proc/meminfo").read_text().splitlines()
                if line.startswith("MemAvailable:")
            ),
            None,
        )
        pci = command(["lspci"])
        profile["display_controllers"] = [
            line
            for line in (pci["stdout"] or "").splitlines()
            if any(
                kind in line for kind in ("VGA compatible", "3D controller", "Display controller")
            )
        ]
    profile["nvcc"] = command(["nvcc", "--version"])
    text = json.dumps(profile, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        target = args.out.resolve()
        if not target.is_relative_to(root):
            p.error("--out must be inside the workspace")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
