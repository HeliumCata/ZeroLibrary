"""Rebuild a pending proposal for only the five never-attempted requests. No execution."""

import json

from fetch_r002 import APPROVED, approved_plan, file_sha
from r002_common import LIMITS, PRIVATE, REPORT

from zero_voice.files import load, require


def proposal():
    parent = approved_plan()
    receipt = REPORT / "evidence.json"
    result = load(receipt)
    require(
        result["plan_sha256"] == APPROVED
        and result["state"] == "STOPPED"
        and result["attempts"] == 1
        and result["not_started"] == 5
        and result["verified_wavs"] == 0,
        "unexpected parent batch",
    )
    ran = load(PRIVATE / "R002-01/run.json")
    first, *remaining = parent["requests"]
    require(
        ran["status"] == "FAILED"
        and all(ran[k] == v for k, v in first.items() if k != "status")
        and [d.name for d in PRIVATE.glob("R002-*")] == ["R002-01"],
        "attempts changed",
    )
    return {
        "request": "R006",
        "status": "pending",
        "scope": "one new sandbox batch; no retry of R002-01",
        "parent_plan_sha256": APPROVED,
        "parent_evidence_sha256": file_sha(receipt),
        **{
            k: parent[k]
            for k in (
                "model",
                "model_revision",
                "codec",
                "codec_revision",
                "files_sha256",
                "weight_bytes",
                "params",
                "cpu_only",
                "gpu_hours",
                "paid_budget",
                "upload",
                "training",
            )
        },
        "extra_download_cap_bytes": 0,
        "storage_cap_bytes": 64 * 1024**2,
        "total_wall_limit_seconds": 540,
        "limits": LIMITS,
        "stop_on_error": True,
        "max_attempts_per_request": 1,
        "requests": remaining,
        "quality_policy": {
            "valid_waveform_with_quiet_interval_at_least_2s": "retain as rejected evidence, skip ranking, continue to next distinct request",
            "quiet_interval": "consecutive 20 ms blocks at or below -50 dBFS RMS",
            "transcript_difference": "quarantine for listening; no automatic approval",
            "stop_batch": "resource or permission issue, load/runtime/decode error, malformed, silent, nonfinite, clipped or out-of-range signal",
        },
        "canonical": False,
        "publishable": False,
        "reference_use": False,
    }


if __name__ == "__main__":
    print(json.dumps(proposal(), ensure_ascii=False, indent=2))
