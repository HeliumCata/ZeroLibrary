"""Read-only adapter for the explicitly authorized C021 trial family."""

import re

from .contracts import check_episode
from .files import parse, require, sha


def corpus_episode(version, md, jsonl, ttsd):
    require(version in ("v2", "v2-re"), "unexpected trial revision")
    speakers = {"S1": ("栞", "shiori"), "S2": ("灯", "akari")}
    rows = [parse(line) for line in jsonl.splitlines()]
    section = None
    dialogue = []
    for line in md.decode().splitlines():
        if line.startswith("## "):
            section = line.split()[1]
        elif line.startswith("**"):
            match = re.fullmatch(r"\*\*([栞灯])\*\*　(.+)", line)
            require(match, "unexpected script line")
            dialogue.append((section, *match.groups()))
    tagged = ttsd.decode().splitlines()
    require(
        len(rows) == len(dialogue) == len(tagged) == {"v2": 12, "v2-re": 10}[version],
        "C021 source lengths differ",
    )
    ep = {
        "schema_version": "0.1",
        "episode_id": "C021",
        "script_revision": version,
        "approval": {"status": "draft", "reference": None},
        "turns": [],
    }
    provenance = {
        "group": "C020-C021-development",
        "status": "REVIEW",
        "sources": {key: sha(v) for key, v in [("md", md), ("jsonl", jsonl), ("ttsd", ttsd)]},
        "turns": [],
    }
    for i, (r, pair, tag) in enumerate(zip(rows, dialogue, tagged, strict=True), 1):
        require(
            set(r)
            == {
                "turn_id",
                "section",
                "speaker",
                "character",
                "language",
                "text",
                "subtitle",
                "source_key",
            },
            "unknown corpus fields",
        )
        require(
            r["speaker"] in speakers and r["language"] == "Chinese", "unknown speaker or language"
        )
        char, speaker = speakers[r["speaker"]]
        require(
            r["character"] == char and (r["section"], char, r["text"]) == pair,
            f"markdown mismatch L{i}",
        )
        require(tag == f"[{r['speaker']}] {r['text']}", f"TTSD mismatch L{i}")
        expected = re.sub(r" ?Hénon–Heiles ?", "埃农、海尔斯", r["subtitle"])
        expected = re.sub(r" ?Hénon 和 Heiles ?", "埃农和海尔斯", expected)
        if version == "v2" and r["turn_id"] == "C021-T038":
            expected = expected.replace(" 2.3 亿年", "两亿三千万年")
        require(expected == r["text"], f"unexplained subtitle transformation L{i}")
        ep["turns"].append(
            {
                "turn_id": r["turn_id"],
                "speaker": speaker,
                "language": "zh",
                "display_text": r["subtitle"],
                "spoken_text": r["text"],
                "visual_events": [],
                "audio_events": [],
                "performance": {
                    "intent": "unspecified",
                    "tone": "unspecified",
                    "intensity": 0,
                    "pace": "normal",
                },
                "pause_after_ms": 0,
            }
        )
        provenance["turns"].append(
            dict(
                line=i,
                **{k: r[k] for k in ("turn_id", "section", "source_key", "speaker", "character")},
            )
        )
    check_episode(ep)
    return ep, provenance
