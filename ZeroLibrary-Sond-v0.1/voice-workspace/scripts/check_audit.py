"""Check local upstream metadata, model transaction accounting, and evidence integrity."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fetch_assets import RESERVE

from zero_voice.files import inside, load, require, sha


def audit():
    snapshots = load("licenses/upstream.lock.json")["evidence"]
    for item in snapshots:
        p = inside(ROOT, item["path"])
        require(sha(p.read_bytes()) == item["sha256"], f"changed snapshot: {p.name}")
    spent = sum(
        json.loads(line)["charge"]
        for line in (ROOT / "state/local/public_downloads.jsonl").read_text().splitlines()
    )
    cap = load("config/policy.json")["max_public_download_bytes_total_before_approval"]
    require(spent + RESERVE <= cap, "cold-start allowance exhausted")
    print(
        f"{len(snapshots)} snapshots intact. Model charges {spent} + reserve {RESERVE} / {cap} bytes."
    )
    for row in load("experiments/2026-12-23/evidence.json"):
        if "case" not in row:
            continue
        folder = inside(ROOT / "runs", row["folder"])
        m = load(folder / "run.json")
        for script, record in [
            ("nano_smoke.py", m),
            ("check_smoke_asr.py", load(folder / row["asr"]) if "asr" in row else None),
        ]:
            if record:
                saved = ROOT / "state/local/first-smoke-source/scripts" / script
                require(
                    sha(saved.read_bytes()) == record["adapter_sha256"],
                    "missing original smoke adapter",
                )
        require(
            sha((ROOT / "requirements-nano.lock").read_bytes()) == m["env"],
            "Nano environment changed",
        )
        require(
            sha((ROOT / "config/nano.assets.json").read_bytes()) == m["asset_lock_sha256"],
            "asset lock changed",
        )
    print("Original inference and transcription adapter hashes verified.")


if __name__ == "__main__":
    audit()
