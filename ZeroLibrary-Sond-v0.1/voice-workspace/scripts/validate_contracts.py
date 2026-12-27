#!/usr/bin/env python3
"""Validate supplied fixture contracts + semantic checks + negative tests. No model needed."""

import hashlib
import sys
from copy import deepcopy
from pathlib import Path

try:
    from jsonschema import Draft202012Validator, ValidationError
except ImportError:
    raise SystemExit("Missing jsonschema: install requirements-dev.txt in an isolated environment.")

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))
from zero_voice.contracts import check_episode, check_manifest
from zero_voice.files import load


def negative(label, f):
    try:
        f()
    except (ValueError, ValidationError):
        print(f"PASS negative: {label}")
    else:
        raise RuntimeError(f"FAIL negative: {label}")


def main():
    for name in ("episode", "render_manifest", "voice_asset"):
        Draft202012Validator.check_schema(load(f"schemas/{name}.schema.json"))
    ep = load("examples/episode.fixture.json")
    m = load("examples/render_manifest.fixture.json")
    sha = hashlib.sha256((ROOT / "examples/episode.fixture.json").read_bytes()).hexdigest()
    check_episode(ep)
    check_manifest(ep, m, sha)
    print("PASS fixture contract and semantic checks")
    bad = deepcopy(ep)
    bad["turns"][1]["turn_id"] = bad["turns"][0]["turn_id"]
    negative("duplicate turn", lambda: check_episode(bad))
    bad = deepcopy(ep)
    bad["turns"][0]["speaker"] = "unknown"
    negative("invalid speaker", lambda: check_episode(bad))
    bad = deepcopy(ep)
    bad["turns"][0]["performance"]["emphasis"][0]["end"] = 999
    negative("out of range text span", lambda: check_episode(bad))
    bad_m = deepcopy(m)
    bad_m["status"] = "approved"
    negative("fixture publication", lambda: check_manifest(ep, bad_m, sha))
    bad_m = deepcopy(m)
    bad_m["turns"][1]["start_sample"] -= 1
    negative("timeline overlap", lambda: check_manifest(ep, bad_m, sha))
    bad_m = deepcopy(m)
    bad_m["turns"][0]["duration_samples"] += 1
    negative("duration mismatch", lambda: check_manifest(ep, bad_m, sha))
    bad_m = deepcopy(m)
    bad_m["turns"][0]["audio_path"] = "../outside.wav"
    negative("relative traversal", lambda: check_manifest(ep, bad_m, sha))
    print(
        "NOTE: WAV integrity checks enabled. Real approval, licensing and alignment gates remain closed."
    )


if __name__ == "__main__":
    main()
