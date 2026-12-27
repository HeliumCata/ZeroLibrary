"""Print an unfunded VG research plan. No model, download or approval operations."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zero_voice.files import load, require, sha


def proposal():
    script = load("benchmarks/audition.json")
    design = script["planned_design"]
    (model,) = [
        m for m in load("config/model_registry.json")["models"] if m["id"] == "moss_voicegenerator"
    ]
    cap = load("config/policy.json")["default_candidate_count_research"]
    (text,) = [e["text"] for e in script["shared"] if e["id"] == design["text_id"]]
    require(
        0 < len(design["seeds"]) <= cap and len(set(design["seeds"])) == len(design["seeds"]),
        "seed count",
    )
    requests = []
    for speaker in ("shiori", "akari"):
        raw = (ROOT / "characters" / speaker / "VOICE_CARD.md").read_bytes()
        (prompt,) = [line[2:] for line in raw.decode().splitlines() if line.startswith("> ")]
        require("首轮设计提示 " + design[speaker] in raw.decode(), "prompt card mismatch")
        for seed in design["seeds"]:
            requests.append(
                {
                    "speaker": speaker,
                    "card_sha256": sha(raw),
                    "instruction_id": design[speaker],
                    "instruction_sha256": sha(prompt.encode()),
                    "text_id": design["text_id"],
                    "text_sha256": sha(text.encode()),
                    "seed": seed,
                    "status": "planned",
                }
            )
    return {
        "request": "R002",
        "status": "pending",
        "scope": "sandbox only",
        "model": model["checkpoint_candidate"],
        "model_revision": model["revision"],
        "codec": model["codec"],
        "codec_revision": model["codec_revision"],
        "files_sha256": sha((ROOT / "licenses/upstream.lock.json").read_bytes()),
        "weight_bytes": model["weight_bytes"] + model["codec_weight_bytes"],
        "extra_download_cap_bytes": 13 * 1024**3,
        "storage_cap_bytes": 24 * 1024**3,
        "cpu_only": True,
        "gpu_hours": 0,
        "paid_budget": 0,
        "upload": False,
        "training": False,
        "total_wall_limit_seconds": 600,
        "stop_on_error": True,
        "params": {
            "dtype": "float32",
            "batch_size": 1,
            "max_new_tokens": 256,
            "text_temperature": 1.5,
            "text_top_p": 1.0,
            "text_top_k": 50,
            "audio_temperature": 1.5,
            "audio_top_p": 0.6,
            "audio_top_k": 50,
            "audio_repetition_penalty": 1.1,
            "reference": None,
        },
        "requests": requests,
    }


if __name__ == "__main__":
    print(json.dumps(proposal(), ensure_ascii=False, indent=2))
