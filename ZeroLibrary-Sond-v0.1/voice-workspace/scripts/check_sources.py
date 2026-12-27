"""Read the allowlisted project files and compare with the last reviewed snapshot."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent.parent
SNAPSHOT = ROOT / "context/project/sources.json"


def read_source(relative):
    path = (PROJECT / relative).resolve()
    if not path.is_relative_to(PROJECT) or not path.is_file():
        raise ValueError(f"missing or outside project: {relative}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != json.loads(SNAPSHOT.read_text())[relative]["sha256"]:
        raise ValueError(f"changed since review: {relative}")
    return data


if __name__ == "__main__":
    snapshot = json.loads(SNAPSHOT.read_text())
    failures = []
    for relative in snapshot:
        try:
            read_source(relative)
        except (OSError, ValueError) as exc:
            failures.append(str(exc))
    print(f"{len(snapshot) - len(failures)}/{len(snapshot)} reviewed project sources unchanged")
    if failures:
        raise SystemExit("\n".join(failures))
