"""Build a non-publishable fixture plan and manifest. Never synthesizes audio."""

import argparse
import json
import sys
from pathlib import Path

from check_sources import ROOT, read_source
from jsonschema import ValidationError

sys.path.insert(0, str(ROOT / "src"))
from zero_voice.files import encode, inside
from zero_voice.ingest import corpus_episode
from zero_voice.mock import run_mock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--episode", default="examples/episode.fixture.json", type=Path)
    group.add_argument("--corpus", choices=["v2", "v2-re"])
    args = parser.parse_args()
    trial = None
    if args.corpus:
        prefix = "ZeroLibrary-Corpus-v0.1/reviews/C021-" + args.corpus
        md, rows, tagged = (
            read_source(prefix + ext) for ext in (".md", ".jsonl", "-moss-ttsd.txt")
        )
        ep, provenance = corpus_episode(args.corpus, md, rows, tagged)
        raw = encode(ep)
        trial = {"raw": rows, "metadata": provenance}
    else:
        raw = inside(ROOT, args.episode).read_bytes()
    output, stats = run_mock(raw, inside(ROOT, "runs/mock"), trial=trial, scope="physics")
    print(json.dumps(dict(path=str(output.relative_to(ROOT)), **stats), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, ValidationError, OSError) as exc:
        raise SystemExit(f"Rejected: {str(exc).splitlines()[0]}") from None
