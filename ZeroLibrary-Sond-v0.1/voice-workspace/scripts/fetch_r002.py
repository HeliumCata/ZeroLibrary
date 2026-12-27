"""One-off, resumable download for the two approved revisions, without hub code execution."""

import concurrent.futures
import fcntl
import hashlib
import json
import os
import shutil
import threading
import time
import urllib.request
from pathlib import Path
from urllib.error import HTTPError, URLError

from plan_casting import ROOT, proposal

from zero_voice.files import encode, inside, load, require, sha

APPROVED = "d10e96be597f5ca710a0da8c19d2fa13f630867920175798a7b35fd22839e233"
LOCAL = ROOT / "state/local/r002"
CHUNK = 64 * 1024**2
RESERVE = 1024**3  # CPU wheels, metadata, probes, and HTTP overhead
GUARD = threading.Lock()


def approved_plan():
    authorization = load("state/R002.approval.json")
    p = inside(ROOT, authorization["plan"])
    require(
        authorization["approved"] is True
        and authorization["request"] == "R002"
        and authorization["scope"] == "one A01 batch only"
        and authorization["plan"] == "experiments/2026-12-23/R002.json"
        and authorization["plan_sha256"] == sha(p.read_bytes()) == APPROVED,
        "R002 scope",
    )
    plan = load(p)
    require(proposal() == plan, "approved request changed")
    return plan


def file_sha(path):
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
        if path.stat().st_size > CHUNK:
            os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        return digest


def expected(plan):
    bundles = {b["repo"]: b for b in load("licenses/upstream.lock.json")["bundles"]}
    assets = []
    for key in ("model", "codec"):
        repo, revision = plan[key], plan[key + "_revision"]
        data = load("state/local/upstream/hf-" + repo.split("/")[-1] + ".json")
        bundle = bundles[repo]
        require(
            data["id"] == repo
            and data["sha"] == revision == bundle["revision"]
            and bundle["license"] == "apache-2.0",
            "revision/license",
        )
        approved = {w["name"]: w for w in bundle["weights"]}
        for entry in data["siblings"]:
            name = entry["rfilename"]
            if name not in approved and name not in {
                "config.json",
                "processor_config.json",
                "tokenizer_config.json",
                "tokenizer.json",
                "chat_template.jinja",
                "added_tokens.json",
                "special_tokens_map.json",
                "merges.txt",
                "vocab.json",
                "model.safetensors.index.json",
            }:
                continue
            size = entry["size"]
            if name in approved:
                require(
                    approved[name]["size"] == size
                    and approved[name]["sha256"] == entry["lfs"]["sha256"],
                    "weight manifest",
                )
            else:
                require(size < 20_000_000, "unexpected metadata size")
            assets.append(
                {
                    "repo": repo,
                    "revision": revision,
                    "name": name,
                    "size": size,
                    "sha256": entry.get("lfs", {}).get("sha256"),
                    "blob": entry["blobId"],
                }
            )
    require(
        sum(a["size"] for a in assets if a["name"].endswith(".safetensors"))
        == plan["weight_bytes"],
        "weight sum",
    )
    return assets


def storage(asset):
    return inside(ROOT, Path("models") / asset["repo"] / asset["revision"] / asset["name"])


def check(path, asset):
    require(path.is_file() and path.stat().st_size == asset["size"], "asset size mismatch")
    if asset["sha256"]:
        require(file_sha(path) == asset["sha256"], "invalid weight digest")
    else:
        body = path.read_bytes()
        require(
            hashlib.sha1(f"blob {len(body)}\0".encode() + body).hexdigest() == asset["blob"],
            "wrong Git blob",
        )


class Downloader:
    def __init__(self, plan):
        self.journal = LOCAL / "transfers.jsonl"
        self.cap = plan["extra_download_cap_bytes"] - RESERVE
        self.spent = 0
        self.completed = set()
        self.prefixes = {}
        self.released = 0
        recovery = LOCAL / "interrupted.json"
        if recovery.exists():
            require(
                file_sha(recovery)
                == "3624ffadcb3850f766affe2e5da950b9591ada08861d12c2512e5182080200be",
                "changed interruption record",
            )
            history = load(recovery)
            with self.journal.open("rb") as f:
                require(
                    sha(f.read(history["prefix_length"])) == history["prefix_sha256"],
                    "changed ledger prefix",
                )
            for event in history["interrupted"]:
                if event["taken"]:
                    key = (event["name"], event["start"])
                    require(
                        key not in self.prefixes and 0 < event["taken"] < CHUNK,
                        "bad interrupted range",
                    )
                    self.prefixes[key] = event["taken"]
                else:
                    # No committed payload. Bound the in-flight 512 KiB buffer, TCP and TLS
                    # separately from the global 1 GiB allowance for wheels and metadata.
                    self.released += CHUNK - history["zero_received_bound"]
            self.spent -= self.released
        if self.journal.exists():
            for line in self.journal.read_text().splitlines():
                e = json.loads(line)
                self.spent += e["charged"]
                if e["status"] == "complete":
                    self.completed.add((e["asset"], e["start"], e["length"]))

    def record(self, filename, at, n, charged, status):
        with self.journal.open("ab") as f:
            f.write(
                encode(
                    {
                        "asset": filename,
                        "start": at,
                        "length": n,
                        "charged": charged,
                        "status": status,
                        "at": time.time(),
                    }
                )
            )
            f.flush()
            os.fsync(f.fileno())

    def block(self, request):
        asset, fd, start, n = request
        name = asset["name"]
        tag = asset["repo"] + "/" + name
        if (tag, start, n) in self.completed:
            return
        url = f"https://huggingface.co/{asset['repo']}/resolve/{asset['revision']}/{name}"
        expected_range = f"bytes {start}-{start + n - 1}/{asset['size']}"
        for attempt in range(2):
            with GUARD:
                require(self.spent + n <= self.cap, "R002 transfer ceiling")
                self.spent += n
                self.record(tag, start, n, n, "reserved")
            taken = 0
            try:
                headers = {"Range": f"bytes={start}-{start + n - 1}"} if n < asset["size"] else {}
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=75) as stream:
                    require(stream.url.startswith("https://"), "protocol")
                    require(
                        (
                            stream.status == 206
                            and stream.headers.get("Content-Range") == expected_range
                        )
                        or (stream.status == 200 and n == asset["size"]),
                        "unexpected byte range",
                    )
                    while taken < n:
                        data = stream.read(min(n - taken, 512 * 1024))
                        if not data:
                            raise OSError("short read")
                        require(os.pwrite(fd, data, start + taken) == len(data), "short write")
                        taken += len(data)
                        if taken % (8 * 1024**2) == 0:
                            os.fdatasync(fd)
                            os.posix_fadvise(
                                fd, start + taken - 8 * 1024**2, 8 * 1024**2, os.POSIX_FADV_DONTNEED
                            )
                os.fdatasync(fd)
                with GUARD:
                    self.record(tag, start, n, 0, "complete")
                    print("complete", name, start, n, flush=True)
                return
            except (URLError, HTTPError, OSError, TimeoutError) as exc:
                with GUARD:
                    print(
                        "interruption",
                        name,
                        start,
                        type(exc).__name__,
                        getattr(exc, "code", None),
                        taken,
                        flush=True,
                    )
                if attempt:
                    raise RuntimeError(f"transfer stopped {name} at {start}") from None
                time.sleep(3)

    def download(self, asset, pool):
        p = storage(asset)
        if p.exists():
            check(p, asset)
            return
        p.parent.mkdir(exist_ok=True, parents=True)
        partial = p.with_suffix(p.suffix + ".r002.part")
        if not partial.exists():
            require(
                not any(k[0] == asset["repo"] + "/" + p.name for k in self.completed),
                "incomplete state",
            )
        with partial.open("r+b" if partial.exists() else "x+b") as f:
            jobs = [
                (asset, f.fileno(), start + skip, min(CHUNK, asset["size"] - start) - skip)
                for start in range(0, asset["size"], CHUNK)
                for skip in [self.prefixes.get((asset["name"], start), 0)]
            ]
            for offset in range(0, len(jobs), 6):
                futures = [pool.submit(self.block, job) for job in jobs[offset : offset + 6]]
                try:
                    concurrent.futures.wait(futures)
                except BaseException:
                    concurrent.futures.wait(futures)
                    raise
                for job in futures:
                    job.result()
        check(partial, asset)
        partial.rename(p)
        print("verified", p.name, asset["size"], flush=True)


def main():
    require(not (ROOT / "runs/casting/R002").exists(), "R002 already consumed")
    plan = approved_plan()
    require(shutil.disk_usage(ROOT).free > plan["storage_cap_bytes"], "disk pressure")
    LOCAL.mkdir(exist_ok=True, parents=True)
    with (
        (LOCAL / "transfer.lock").open("a") as lock,
        concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        down = Downloader(plan)
        jobs = expected(plan)
        for a in sorted(jobs, key=lambda a: -a["size"]):
            down.download(a, pool)
        print("R002 model ledger", down.spent, "of", down.cap, flush=True)


if __name__ == "__main__":
    main()
