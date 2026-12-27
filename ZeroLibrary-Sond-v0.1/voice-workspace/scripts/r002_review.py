"""Make local, level-matched listening copies from verified R002 evidence, never a G1 decision."""

import base64
import math
import secrets
import sys

from check_smoke_asr import distance, normalize
from r002_common import BATCH, PRIVATE, RATE, ROOT, environment, offline
from r002_worker import gate, levels, pcm16_wav

from zero_voice.files import atomic, encode, load, require, sha

ROLES = {
    "shiori": ("雨森 栞", "清透、放松，像刚发现一个细节。留意气声有没有遮住字音。"),
    "akari": ("宵野間 灯", "柔和、从容，像在和同伴一起核对。留意停顿和收尾是否自然。"),
}


def transcript_state(text, report):
    ref, hyp = normalize(text), normalize(report["raw_transcript"])
    require(
        ref == report["expected"]
        and hyp == report["observed"]
        and distance(ref, hyp) == report["edits"]
        and report["result"] == ("MATCH" if ref == hyp else "REVIEW"),
        "ASR record drift",
    )
    return "audition" if ref == hyp else "listen_for_words"


def new_code(used):
    alphabet = "BCDFGHJKLMNPQRTVWXYZ"
    while True:
        code = "".join(secrets.choice(s) for s in (alphabet, "23456789", alphabet, "23456789"))
        if code not in used:
            return code


def pitch(x):
    """Descriptive autocorrelation on 40 ms windows, no identity classification."""
    import numpy as np

    estimates = []
    hop = RATE // 100
    width = 4 * hop
    for i in range(0, len(x) - width + 1, hop):
        v = x[i : i + width]
        v = v - v.mean()
        if v @ v / width < 1e-5:
            continue
        ac = np.correlate(v, v, "full")[width - 1 :]
        ac = ac / ac[0]
        peaks = np.flatnonzero((ac[1:-1] > ac[:-2]) & (ac[1:-1] >= ac[2:])) + 1
        peaks = peaks[(peaks >= RATE // 400) & (peaks <= RATE // 75)]
        if peaks.size:
            lag = peaks[np.argmax(ac[peaks])]
            if ac[lag] >= 0.55:
                estimates.append(RATE / int(lag))
    return {
        "periodic_frames": len(estimates),
        "p25_median_p75_hz": np.percentile(estimates, [25, 50, 75]).tolist() if estimates else None,
    }


def measurements(x):
    import numpy as np
    import pyloudnorm as pyln
    from scipy.signal import resample_poly

    lufs = float(pyln.Meter(RATE).integrated_loudness(x))
    peak = float(np.max(np.abs(resample_poly(x, 4, 1))))
    require(math.isfinite(lufs) and peak > 0, "unmeasurable audio")
    return {"lufs": lufs, "oversampled_4x_peak_db": 20 * math.log10(peak)}


def match_copy(x, target, stats):
    import numpy as np

    gain = target - stats["lufs"]
    wav = pcm16_wav(x * 10 ** (gain / 20))
    converted = np.frombuffer(wav[44:], "<i2").astype("float64") / 32768
    result = measurements(converted)
    require(
        abs(result["lufs"] - target) < 0.1 and result["oversampled_4x_peak_db"] < -1.0,
        "level mismatch",
    )
    return wav, {**result, "gain_db": gain, "target_lufs": target}


def render(cards):
    """No model names, paths, seeds, system state, or raw transcript hypotheses in the page."""
    sections = []
    for role, (name, prompt) in ROLES.items():
        blocks = []
        for key, speaker, mode, wav in cards:
            if speaker != role:
                continue
            data = base64.b64encode(wav).decode()
            label = "逐字复核" if mode == "listen_for_words" else "首句初听"
            choices = (
                ("待查", "字音无误，待复审", "有错漏")
                if mode == "listen_for_words"
                else ("待查", "保留", "否决", "有错漏")
            )
            options = "".join(f"<option>{s}</option>" for s in choices)
            blocks.append(f'''<article data-id="{key}" data-name="{name}">
<div class="top"><b>{key}</b><small>{label}</small></div>
<audio controls preload="metadata" aria-label="{key} 试听" src="data:audio/wav;base64,{data}"></audio>
<label>听后意见<select aria-label="{key} 意见">{options}</select></label>
<textarea rows="2" aria-label="{key} 备注" placeholder="错漏发生在几秒？哪些地方自然或出戏？"></textarea></article>''')
        if blocks:
            sections.append(
                f'<section><h2>{name}</h2><p>{prompt}</p><div class="cards">{"".join(blocks)}</div></section>'
            )
    require(len(sections) > 0, "no clips to present")
    template = (ROOT / "benchmarks/listening.html").read_text()
    return template.replace("<!--CARDS-->", "".join(sections)).encode()


def main():
    import numpy as np

    batch = load(PRIVATE / "batch.json")
    require(
        batch["state"] == "COMPLETE" and not batch["publishable"], "need a completed sandbox batch"
    )
    plan = load(PRIVATE / "plan.json")
    env = environment("vg")
    rows = []
    for i, req in enumerate(plan["requests"], 1):
        folder = PRIVATE / f"R002-{i:02d}"
        row = load(folder / "run.json")
        asr = load(folder / "asr.json")
        data = (folder / "original.f32le").read_bytes()
        require(
            row["status"] == "WAV_VERIFIED"
            and not row["publishable"]
            and row["env_sha256"] == env
            and row["raw_sha256"] == sha(data)
            and row["speaker"] == req["speaker"]
            and row["seed"] == req["seed"]
            and sha(row["text"].encode()) == req["text_sha256"]
            and row["wav_sha256"]
            == asr["wav_sha256"]
            == sha((folder / "sandbox.wav").read_bytes()),
            "source mismatch",
        )
        x = np.frombuffer(data, "<f4").astype("float64")
        gate(levels(x))
        require(sha(pcm16_wav(x)) == row["wav_sha256"], "non-reproducible PCM")
        mode = transcript_state(row["text"], asr)
        rows.append((row, x, measurements(x), mode))
    target = min([-23.0] + [s["lufs"] - s["oversampled_4x_peak_db"] - 1.5 for _, _, s, _ in rows])
    secrets.SystemRandom().shuffle(rows)
    cards = []
    mapping = {}
    for row, x, stats, mode in rows:
        code = new_code(mapping)
        wav, measures = match_copy(x, target, stats)
        mapping[code] = {
            "run_id": row["run_id"],
            "speaker": row["speaker"],
            "source_wav_sha256": row["wav_sha256"],
            "copy_sha256": sha(wav),
            "mode": mode,
            "input": stats,
            "copy": measures,
            "pitch": pitch(x),
            "human_review": None,
        }
        cards.append((code, row["speaker"], mode, wav))
    html = render(cards)
    out = BATCH / "blind"
    require(
        not out.exists() and not (PRIVATE / "key.json").exists(),
        "existing anonymous set is immutable",
    )
    out.mkdir(mode=0o700)
    atomic(PRIVATE / "key.json", encode(mapping))
    for code, _, _, wav in cards:
        atomic(out / (code + ".wav"), wav)
    atomic(out / "index.html", html)
    print(
        len(cards),
        "copies at",
        round(target, 2),
        "LUFS",
        sum(s[2] == "audition" for s in cards),
        "text matches",
    )


if __name__ == "__main__" and sys.argv[1:] == ["--make-copies"]:
    offline()
    main()
