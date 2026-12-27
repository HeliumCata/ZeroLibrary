"""Development contract gates. No human approval resolver or production release path."""

import re
import wave
from functools import lru_cache

from jsonschema import Draft202012Validator

from .files import encode, inside, load, require, sha


@lru_cache
def validator(name):
    schema = load(f"schemas/{name}.schema.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def check_episode(ep):
    encode(ep)
    validator("episode").validate(ep)
    ids = [t["turn_id"] for t in ep["turns"]]
    require(len(ids) == len(set(ids)), "duplicate turn_id")
    for key in (ep["episode_id"], ep["script_revision"], *ids):
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", key), "unsafe identifier")
    if ep["approval"]["status"] == "fixture":
        require(ep["approval"]["reference"] is None, "fixture cannot carry approval")
    for t in ep["turns"]:
        for value in (t["display_text"], t.get("spoken_text", "ok")):
            require(
                value.strip() and not re.search(r"[\x00-\x08\x0b-\x1f\x7f]", value),
                "empty or invalid text",
            )
        events = t["visual_events"] + t["audio_events"]
        eids = [e["event_id"] for e in events]
        require(len(eids) == len(set(eids)), "duplicate event_id in turn")
        anchors = [e["anchor"] for e in events] + [
            p["anchor"] for p in t["performance"].get("pauses", [])
        ]
        spans = t["performance"].get("emphasis", []) + [
            a["span"] for a in anchors if a["kind"] == "text_span"
        ]
        for span in spans:
            require(0 <= span["start"] < span["end"] <= len(t["display_text"]), "invalid text span")


def check_wav(package, turn, rate, channels):
    require(package and turn["audio_path"] and turn["audio_sha256"], "missing audio evidence")
    path = inside(package, turn["audio_path"])
    require(path.is_file() and path.suffix.lower() == ".wav", "missing WAV")
    require(sha(path.read_bytes()) == turn["audio_sha256"], "wrong audio hash")
    try:
        with wave.open(str(path), "rb") as wav:
            frames = wav.getnframes()
            require(frames == turn["duration_samples"] and frames > 0, "wrong WAV frames")
            require(
                wav.getnchannels() == channels and wav.getframerate() == rate, "wrong WAV format"
            )
            require(
                len(wav.readframes(frames)) == frames * channels * wav.getsampwidth(),
                "truncated WAV",
            )
    except (EOFError, wave.Error) as exc:
        raise ValueError("invalid WAV") from exc


def check_manifest(ep, manifest, script_sha, package=None):
    check_episode(ep)
    m = manifest
    validator("render_manifest").validate(m)
    require(
        m["episode_id"] == ep["episode_id"] and m["script_revision"] == ep["script_revision"],
        "script identity mismatch",
    )
    require(m["script_sha256"] == script_sha, "script hash mismatch")
    require(len(m["turns"]) == len(ep["turns"]), "turn count mismatch")
    fixture = m["artifact_kind"] == "fixture"
    if fixture:
        require(
            m["status"] == "draft" and m["approval_ref"] is None, "fixture publication forbidden"
        )
    else:
        require(ep["approval"]["status"] == "approved", "upstream not approved")
    cursor = 0
    for t, src in zip(m["turns"], ep["turns"], strict=True):
        require(
            all(t[key] == src[key] for key in ("turn_id", "speaker", "display_text")),
            "turn identity or display text mismatch",
        )
        require(
            t["spoken_text"].strip()
            and t["spoken_text"] == src.get("spoken_text", t["spoken_text"]),
            "spoken text mismatch",
        )
        require(t["start_sample"] == cursor, "gap/overlap outside explicit pause")
        require(t["end_sample"] - cursor == t["duration_samples"], "duration mismatch")
        expected_pause = (src["pause_after_ms"] * m["sample_rate_hz"] + 500) // 1000
        require(t["pause_after_samples"] == expected_pause, "pause mismatch")
        events = {e["event_id"]: e for e in src["visual_events"] + src["audio_events"]}
        require(
            len(events) == len(t["events"]) and {e["event_id"] for e in t["events"]} == set(events),
            "event mismatch",
        )
        for e in t["events"]:
            event = events[e["event_id"]]
            require(e["kind"] == event["kind"], "wrong event kind")
            if e["sample"] is not None:
                anchor = event["anchor"]["kind"]
                if anchor == "text_span":
                    require(
                        t["alignment_level"] != "turn" and cursor <= e["sample"] < t["end_sample"],
                        "unaligned text event or outside turn",
                    )
                else:
                    require(
                        e["sample"] == (cursor if anchor == "turn_start" else t["end_sample"]),
                        "incorrect boundary anchor",
                    )
        if fixture:
            require(
                t["qc_status"] == "fixture"
                and t["alignment_level"] == "turn"
                and all(
                    t[k] is None
                    for k in (
                        "audio_path",
                        "audio_sha256",
                        "reference_revision",
                        "model_revision",
                        "alignment_path",
                    )
                ),
                "fixture evidence invalid",
            )
            require(all(c["status"] == "unsupported" for c in t["controls"]), "mock control claim")
        else:
            require(
                t["qc_status"] != "fixture" and t["model_revision"] and t["reference_revision"],
                "missing real provenance",
            )
            check_wav(package, t, m["sample_rate_hz"], m["channels"])
            if t["alignment_level"] != "turn":
                require(
                    t["alignment_path"] and inside(package, t["alignment_path"]).is_file(),
                    "missing alignment",
                )
        cursor = t["end_sample"] + t["pause_after_samples"]
    require(cursor == m["total_samples"], "total samples mismatch")
    if not fixture:
        raise ValueError("APPROVAL_MISSING: real input, license and release records not integrated")
