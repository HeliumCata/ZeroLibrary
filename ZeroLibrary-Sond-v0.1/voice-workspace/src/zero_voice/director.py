"""Preserve subtitle coordinates and report every unsupported control."""

import re
from difflib import SequenceMatcher

from .files import encode, require, sha


def reading(turn, lexicon, scope):
    text = turn["display_text"]
    if "spoken_text" in turn:
        spoken = turn["spoken_text"]
        spans = [
            {"display": [i, j], "spoken": [a, b], "source": "upstream", "operation": op}
            for op, i, j, a, b in SequenceMatcher(None, text, spoken, autojunk=False).get_opcodes()
        ]
        return spoken, spans, []
    entries = {}
    for rule in lexicon["entries"]:
        if rule["scope"] not in ("global", scope) or rule["language"] not in (
            "mixed",
            turn["language"],
        ):
            continue
        term = rule["term"]
        require(term.strip() and rule["reading"].strip(), "invalid lexicon entry")
        if rule["status"] not in ("approved", "proposed"):
            continue
        if term in entries:
            require(entries[term] == rule, "ambiguous lexicon")
        entries[term] = rule

    def boundary(term):
        key = r"[a-zA-Z0-9_]"
        prefix = r"(?<![0-9.])" if term[0].isdigit() else ""
        if re.match(key, term[0]):
            prefix += f"(?<!{key})"
        suffix = f"(?!{key})" if re.match(key, term[-1]) else ""
        return prefix + re.escape(term) + suffix

    result, spans, issues = [], [], []
    pos = spoken_pos = 0

    def append(end, replacement, source):
        nonlocal pos, spoken_pos
        if end > pos:
            result.append(replacement)
            spans.append(
                {
                    "display": [pos, end],
                    "spoken": [spoken_pos, spoken_pos + len(replacement)],
                    "source": source,
                }
            )
            spoken_pos += len(replacement)
            pos = end

    if entries:
        pattern = "|".join(boundary(key) for key in sorted(entries, key=len, reverse=True))
        for match in re.finditer(pattern, text):
            rule = entries[match.group()]
            append(match.start(), text[pos : match.start()], "identity")
            if rule["status"] == "approved":
                append(match.end(), rule["reading"], rule["source"])
            else:
                issues.append(
                    {"term": match.group(), "span": list(match.span()), "reason": "not approved"}
                )
                append(match.end(), match.group(), "identity")
    append(len(text), text[pos:], "identity")
    return "".join(result), spans, issues


def plan_turn(turn, lexicon, scope, rate):
    spoken, spans, issues = reading(turn, lexicon, scope)
    perf = turn["performance"]
    controls = [
        {"control": k, "status": "unsupported", "detail": "Mock has no acoustic output."}
        for k in perf
    ]
    controls += [
        {
            "control": "audio_event/" + e["event_id"],
            "status": "unsupported",
            "detail": "No authorized audio material or synthesis.",
        }
        for e in turn["audio_events"]
    ]
    request = {
        "adapter": "mock-v1",
        "model_revision": None,
        "codec_revision": None,
        "reference_sha256": None,
        "seed": None,
        "sampling": {},
        "rate": rate,
        "schema": "0.1",
        "lexicon_revision": lexicon["version"],
        "lexicon_sha256": sha(encode(lexicon)),
        "scope": scope,
        "speaker": turn["speaker"],
        "language": turn["language"],
        "compiled_input": spoken,
        "performance": perf,
        "audio_events": turn["audio_events"],
        "display_text": turn["display_text"],
    }
    return {
        "turn_id": turn["turn_id"],
        "request": request,
        "cache_key": sha(encode(request)),
        "spoken_text": spoken,
        "mapping": spans,
        "issues": issues,
        "controls": controls,
        "visual_events": turn["visual_events"],
        "pause_after_ms": turn["pause_after_ms"],
        "blocked": any(p["required"] for p in perf.get("pauses", [])),
    }
