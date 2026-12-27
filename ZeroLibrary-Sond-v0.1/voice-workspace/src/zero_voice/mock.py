"""Single-host fixture runner. Cache contains no waveform or acoustic timings."""

import fcntl
import time
import uuid
from datetime import UTC, datetime

from .contracts import check_episode, check_manifest
from .director import plan_turn
from .files import atomic, encode, inside, load, parse, require, sha


class MockAdapter:
    @staticmethod
    def synthesize(request):
        # Arbitrary development clock. Never use to estimate actual performance.
        return {"duration_samples": len(request["compiled_input"]) * request["rate"] // 5}


def get_turn(plan, cache, adapter, retries, stats):
    key = plan["cache_key"]
    entry = inside(cache, key + ".json")
    with inside(cache, key + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if entry.exists():
            saved = parse(entry.read_bytes())
            require(
                saved["key"] == key and saved["sha256"] == sha(encode(saved["result"])),
                "corrupt cache",
            )
            stats["hits"] += 1
            result = saved["result"]
        else:
            for attempt in range(retries + 1):
                stats["attempts"] += 1
                try:
                    result = adapter.synthesize(plan["request"])
                    break
                except TimeoutError:
                    stats["errors"].append(
                        {"turn": plan["turn_id"], "attempt": attempt + 1, "reason": "TIMEOUT"}
                    )
                    if attempt == retries:
                        raise
            require(
                type(result.get("duration_samples")) is int and result["duration_samples"] > 0,
                "invalid mock duration",
            )
            atomic(entry, encode({"key": key, "result": result, "sha256": sha(encode(result))}))
            stats["misses"] += 1
        return result["duration_samples"]


def assemble(ep, plan, durations, run_id, channels):
    clock = 0
    turns = []
    rate = plan["sample_rate_hz"]
    for src, part, duration in zip(ep["turns"], plan["turns"], durations, strict=True):
        end = clock + duration
        pause = (part["pause_after_ms"] * rate + 500) // 1000
        events = []
        for event in src["visual_events"] + src["audio_events"]:
            boundary = {"turn_start": clock, "turn_end": end}.get(event["anchor"]["kind"])
            # No acoustic event is executed. Only mock visual boundaries can be placed.
            if event in src["audio_events"]:
                boundary = None
            events.append(
                {
                    "event_id": event["event_id"],
                    "kind": event["kind"],
                    "sample": boundary,
                    "status": "unresolved" if boundary is None else "resolved",
                }
            )
        turns.append(
            {
                "turn_id": src["turn_id"],
                "speaker": src["speaker"],
                "display_text": src["display_text"],
                "spoken_text": part["spoken_text"],
                "start_sample": clock,
                "end_sample": end,
                "duration_samples": duration,
                "pause_after_samples": pause,
                "audio_path": None,
                "audio_sha256": None,
                "reference_revision": None,
                "model_revision": None,
                "run_id": run_id,
                "qc_status": "fixture",
                "alignment_level": "turn",
                "alignment_path": None,
                "events": events,
                "controls": part["controls"],
            }
        )
        clock = end + pause
    return {
        "schema_version": "0.1",
        "artifact_kind": "fixture",
        "status": "draft",
        "episode_id": ep["episode_id"],
        "script_revision": ep["script_revision"],
        "script_sha256": plan["script_sha256"],
        "render_revision": run_id,
        "approval_ref": None,
        "sample_rate_hz": rate,
        "channels": channels,
        "lexicon_revision": plan["lexicon_revision"],
        "total_samples": clock,
        "turns": turns,
    }


def run_mock(raw, output, *, scope="global", trial=None, adapter=None, lexicon=None):
    ep = parse(raw)
    check_episode(ep)
    is_fixture = ep["approval"]["status"] == "fixture"
    if trial is not None:
        require(
            ep["episode_id"] == "C021"
            and ep["approval"]["status"] == "draft"
            and trial["metadata"]["status"] == "REVIEW"
            and trial["metadata"]["sources"]["jsonl"] == sha(trial["raw"]),
            "bad trial provenance",
        )
    else:
        require(is_fixture, "APPROVAL_MISSING: only explicit development fixtures allowed")
    policy = load("config/policy.json")
    adapter = adapter or MockAdapter()
    lexicon = lexicon or load("pronunciation/lexicon.json")
    rate = policy["proposed_output_sample_rate_hz"]
    run_id = "mock-" + uuid.uuid4().hex
    started = time.monotonic()
    cache = inside(output, "cache")
    cache.mkdir(parents=True, exist_ok=True)
    folder = inside(output, run_id)
    folder.mkdir()
    stats = {
        "run_id": run_id,
        "started_utc": datetime.now(UTC).isoformat(),
        "hits": 0,
        "misses": 0,
        "attempts": 0,
        "errors": [],
        "script_sha256": sha(raw),
        "artifact_kind": "fixture",
        "publishable": False,
    }
    try:
        atomic(folder / "episode.json", raw)
        if trial:
            atomic(folder / "source.jsonl", trial["raw"])
            atomic(folder / "source-map.json", encode(trial["metadata"]))
        turns = [plan_turn(turn, lexicon, scope, rate) for turn in ep["turns"]]
        plan = {
            "artifact_kind": "fixture",
            "adapter": "mock-v1",
            "script_sha256": sha(raw),
            "sample_rate_hz": rate,
            "lexicon_revision": lexicon["version"],
            "turns": turns,
            "timing": "synthetic, no WAV",
            "run_id": run_id,
        }
        atomic(folder / "plan.json", encode(plan))
        require(not any(t["blocked"] for t in turns), "UNSUPPORTED_CONTROL: required pause")
        durations = [
            get_turn(t, cache, adapter, policy["max_retries_per_turn"], stats) for t in turns
        ]
        manifest = assemble(ep, plan, durations, run_id, policy["proposed_output_channels"])
        check_manifest(ep, manifest, sha(raw))
        atomic(folder / "manifest.json", encode(manifest))
        check_manifest(ep, parse((folder / "manifest.json").read_bytes()), sha(raw))
        stats.update(
            status="PASSED",
            turns=len(turns),
            manifest_sha256=sha(encode(manifest)),
            plan_sha256=sha(encode(plan)),
        )
    except Exception as exc:
        stats.update(status="FAILED", reason=type(exc).__name__, detail=str(exc)[:200])
        raise
    finally:
        stats["wall_seconds"] = time.monotonic() - started
        atomic(folder / "run.json", encode(stats))
    return folder, stats
