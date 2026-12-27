"""Fetch only pinned public model data. Count attempts conservatively, even interrupted ones."""

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "state/local"
RESERVE = 256 * 1024**2  # Separate ceiling for metadata, wheels and probe traffic.


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def assets(group):
    return json.loads((ROOT / "config" / (group + ".assets.json")).read_text())


def target(asset):
    path = ROOT / "models" / asset["repo"] / asset["revision"] / asset["file"]
    if not path.resolve().is_relative_to(ROOT / "models") or path.is_symlink():
        raise ValueError("unsafe asset path")
    return path


def verify(group):
    verified = {}
    for a in assets(group):
        p = target(a)
        if not p.is_file() or p.stat().st_size != a["size"] or sha(p) != a["sha256"]:
            raise ValueError("missing or invalid asset: " + a["file"])
        verified[a["file"]] = p
    return verified


def fetch(group):
    ceiling = json.loads((ROOT / "config/policy.json").read_text())[
        "max_public_download_bytes_total_before_approval"
    ]
    LOCAL.mkdir(exist_ok=True, parents=True)
    with (LOCAL / "public_downloads.jsonl").open("a+") as log:
        fcntl.flock(log, fcntl.LOCK_EX)
        log.seek(0)
        used = sum(json.loads(line)["charge"] for line in log)
        pending = []
        for a in assets(group):
            p = target(a)
            if p.exists():
                if p.stat().st_size != a["size"] or sha(p) != a["sha256"]:
                    raise ValueError(f"file changed, refusing overwrite: {p.name}")
                continue
            pending.append((a, p))
        total = sum(a["size"] for a, _ in pending)
        print("remaining payload", total, "charged", used, "reserve", RESERVE, flush=True)
        if total + used + RESERVE > ceiling or shutil.disk_usage(ROOT).free < 2 * total:
            raise ValueError("download or storage budget exceeded")
        for a, p in pending:
            p.parent.mkdir(parents=True, exist_ok=True)
            url = f"https://huggingface.co/{a['repo']}/resolve/{a['revision']}/{a['file']}"
            tmp = p.with_name(f"{p.name}.{time.time_ns()}.part")
            print("fetch", p.name, a["size"], flush=True)
            try:
                with urlopen(url, timeout=45) as stream:
                    if not stream.url.startswith("https://") or stream.status != 200:
                        raise ValueError("unexpected response")
                    entry = {"at": time.time(), "group": group, "file": p.name, "charge": a["size"]}
                    log.write(json.dumps(entry) + "\n")
                    log.flush()
                    os.fsync(log.fileno())
                    with tmp.open("xb") as output:
                        while output.tell() < a["size"]:
                            chunk = stream.read(min(1024**2, a["size"] - output.tell()))
                            if not chunk:
                                raise ValueError("partial download")
                            output.write(chunk)
                        if stream.read(1):
                            raise ValueError("size mismatch")
                if sha(tmp) != a["sha256"]:
                    raise ValueError("checksum mismatch")
                tmp.rename(p)
            except (HTTPError, URLError, OSError) as exc:
                raise SystemExit(
                    f"{p.name}: {type(exc).__name__}, HTTP {getattr(exc, 'code', None)}"
                ) from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=["nano", "asr"])
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if not args.verify_only:
        fetch(args.group)
    print("verified", len(verify(args.group)), args.group)
