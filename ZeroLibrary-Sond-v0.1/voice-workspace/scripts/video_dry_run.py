#!/usr/bin/env python3
"""Read-only, proposal-level sample clock consumer. Produces no media."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from jsonschema import ValidationError

from zero_voice.contracts import validator
from zero_voice.files import parse, require


def nearest_frame(sample, rate, fps_num, fps_den):
    numerator, denominator = sample * fps_num, rate * fps_den
    return (2 * numerator + denominator) // (2 * denominator)


def floor_frame(sample, rate, fps_num, fps_den):
    return sample * fps_num // (rate * fps_den)


def ceil_frame(sample, rate, fps_num, fps_den):
    numerator, denominator = sample * fps_num, rate * fps_den
    return (numerator + denominator - 1) // denominator


def consume(manifest, fps_num, fps_den):
    validator("render_manifest").validate(manifest)
    require(
        manifest["artifact_kind"] == "real" and manifest["status"] == "approved",
        "UNAPPROVED_ARTIFACT",
    )
    require(manifest["approval_ref"], "MISSING_APPROVAL")
    rate = manifest["sample_rate_hz"]
    require(fps_num > 0 and fps_den > 0 and rate > 0, "INVALID_CLOCK")
    cursor, events, tracks = 0, [], {"shiori": [], "akari": []}
    ids = [t["turn_id"] for t in manifest["turns"]]
    require(len(set(ids)) == len(ids), "DUPLICATE_TURN")
    for turn in manifest["turns"]:
        require(
            len({e["event_id"] for e in turn["events"]}) == len(turn["events"]), "DUPLICATE_EVENT"
        )
        require(
            turn["qc_status"] == "approved" and turn["audio_path"] and turn["audio_sha256"],
            "AUDIO_NOT_APPROVED",
        )
        require(
            turn["duration_samples"] == turn["end_sample"] - turn["start_sample"],
            "DURATION_MISMATCH",
        )
        require(turn["start_sample"] == cursor, "TIMELINE_GAP_OR_OVERLAP")
        require(turn["end_sample"] <= manifest["total_samples"], "TURN_AFTER_TOTAL")
        tracks[turn["speaker"]].append(turn["turn_id"])
        for event in turn["events"]:
            require(event["sample"] is not None, "UNRESOLVED_EVENT")
            require(
                turn["start_sample"] <= event["sample"] <= turn["end_sample"], "EVENT_OUTSIDE_TURN"
            )
            events.append(
                {
                    "turn_id": turn["turn_id"],
                    "event_id": event["event_id"],
                    "speaker": turn["speaker"],
                    "sample": event["sample"],
                    "nearest_frame": nearest_frame(event["sample"], rate, fps_num, fps_den),
                    "source_anchor": event["sample"] in (turn["start_sample"], turn["end_sample"]),
                }
            )
        cursor = turn["end_sample"] + turn["pause_after_samples"]
    require(cursor == manifest["total_samples"], "TOTAL_SAMPLE_MISMATCH")
    return {
        "status": "dry-run-only",
        "consumed": False,
        "artifact_kind": manifest["artifact_kind"],
        "timeline_rate_hz": rate,
        "video_fps": [fps_num, fps_den],
        "total_samples": cursor,
        "total_frame_nearest": nearest_frame(cursor, rate, fps_num, fps_den),
        "interval_rounding": "floor-start/ceil-end to cover",
        "role_tracks": tracks,
        "events": events,
    }


def preview_fixture(manifest, fps_num, fps_den):
    """Validate a fixture timeline and show derived frame indices without consuming it."""
    validator("render_manifest").validate(manifest)
    require(
        manifest["artifact_kind"] == "fixture" and manifest["status"] == "draft",
        "NOT_A_FIXTURE_DRAFT",
    )
    require(fps_num > 0 and fps_den > 0 and manifest["sample_rate_hz"] > 0, "INVALID_CLOCK")
    cursor, rows, tracks, events = 0, [], {"shiori": [], "akari": []}, []
    rate = manifest["sample_rate_hz"]
    ids = [t["turn_id"] for t in manifest["turns"]]
    require(len(set(ids)) == len(ids), "DUPLICATE_TURN")
    for turn in manifest["turns"]:
        require(
            len({e["event_id"] for e in turn["events"]}) == len(turn["events"]), "DUPLICATE_EVENT"
        )
        require(
            turn["qc_status"] == "fixture"
            and turn["audio_path"] is None
            and turn["audio_sha256"] is None
            and turn["alignment_level"] == "turn",
            "NOT_A_FIXTURE_DRAFT",
        )
        require(turn["start_sample"] == cursor, "TIMELINE_GAP_OR_OVERLAP")
        require(
            turn["duration_samples"] == turn["end_sample"] - turn["start_sample"],
            "DURATION_MISMATCH",
        )
        require(turn["end_sample"] <= manifest["total_samples"], "TURN_AFTER_TOTAL")
        tracks[turn["speaker"]].append(turn["turn_id"])
        rows.append(
            {
                "turn_id": turn["turn_id"],
                "speaker": turn["speaker"],
                "start_sample": turn["start_sample"],
                "end_sample": turn["end_sample"],
                "duration_samples": turn["duration_samples"],
                "pause_after_samples": turn["pause_after_samples"],
                "start_frame_floor": floor_frame(turn["start_sample"], rate, fps_num, fps_den),
                "end_frame_ceil": ceil_frame(turn["end_sample"], rate, fps_num, fps_den),
                "end_frame_nearest": nearest_frame(turn["end_sample"], rate, fps_num, fps_den),
                "next_frame_start_floor": floor_frame(
                    turn["end_sample"] + turn["pause_after_samples"], rate, fps_num, fps_den
                ),
            }
        )
        for event in turn["events"]:
            require(
                event["sample"] is None
                if event["status"] == "unresolved"
                else turn["start_sample"] <= event["sample"] <= turn["end_sample"],
                "EVENT_OUTSIDE_TURN",
            )
            events.append(
                {
                    "turn_id": turn["turn_id"],
                    "event_id": event["event_id"],
                    "speaker": turn["speaker"],
                    "sample": event["sample"],
                    "status": event["status"],
                    "nearest_frame": None
                    if event["sample"] is None
                    else nearest_frame(event["sample"], rate, fps_num, fps_den),
                }
            )
        cursor = turn["end_sample"] + turn["pause_after_samples"]
    require(cursor == manifest["total_samples"], "TOTAL_SAMPLE_MISMATCH")
    return {
        "status": "fixture-preview",
        "consumed": False,
        "artifact_kind": "fixture",
        "timeline_rate_hz": rate,
        "total_samples": cursor,
        "video_fps": [fps_num, fps_den],
        "total_frame_nearest": nearest_frame(cursor, rate, fps_num, fps_den),
        "role_tracks": tracks,
        "turns": rows,
        "events": events,
        "rejection": "UNAPPROVED_ARTIFACT",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--fps-num", type=int, default=30)
    parser.add_argument("--fps-den", type=int, default=1)
    args = parser.parse_args()
    manifest = parse(args.manifest.read_bytes())
    if manifest["artifact_kind"] == "fixture":
        result = preview_fixture(manifest, args.fps_num, args.fps_den)
    else:
        result = consume(manifest, args.fps_num, args.fps_den)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, TypeError, ValueError, ValidationError) as exc:
        print(f"rejected: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
