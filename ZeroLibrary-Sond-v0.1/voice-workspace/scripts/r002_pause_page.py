"""Render the unedited rejected diagnostic with a sample-derived waveform, for offline review."""

import base64
import html
import sys

from diagnose_r002 import NAME, OUT, original, quiet_spans
from r002_common import RATE

from zero_voice.files import atomic, load, require, sha


def build():
    import numpy as np

    row, x = original()
    report = load(OUT / "diagnostic.json")
    wav = (OUT / NAME).read_bytes()
    require(
        sha(wav) == report["wav_sha256"] and report["eligible"] is False,
        "not a rejected diagnostic",
    )
    gap = quiet_spans(x)[0]
    width = 1000
    l = gap["first_frame"] / len(x) * width
    r = gap["end_exclusive"] / len(x) * width
    samples = np.array_split(x, width)
    bars = "".join(
        f"M{i} {100 - 125 * float(np.max(v)):.1f}V{100 - 125 * float(np.min(v)):.1f}"
        for i, v in enumerate(samples)
    )
    line = html.escape(row["text"])
    length = len(x) / RATE
    data = base64.b64encode(wav).decode()
    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>零点图书馆 · 首句停顿检查</title><style>
*{{box-sizing:border-box}}body{{background:#f2f3ee;color:#193831;margin:0;font:16px/1.75 system-ui,sans-serif}}
main{{max-width:900px;margin:auto;padding:5vh 22px}}header,.row{{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}}
header{{border-bottom:1px solid #bed0c5;padding-bottom:15px}}header strong{{color:#934821;font-size:14px}}
h1{{font:600 clamp(24px,4vw,36px)/1.45 "Noto Serif CJK SC",serif;margin:34px 0 12px}}
p{{color:#48655d}}section{{background:#fffffb;padding:24px;border:1px solid #ccdad0;border-radius:16px;margin:24px 0}}
blockquote{{font-size:clamp(19px,3vw,25px);margin:0 0 16px}}.row{{font-size:14px;color:#4b665e}}.pause{{color:#994c1d}}
svg{{width:100%;display:block;margin:10px 0 0;cursor:pointer}}audio{{width:100%;margin:18px 0 12px}}
button{{border:1px solid #b9cfc1;border-radius:9px;padding:9px 15px;font:inherit;font-size:14px;color:#204e41;background:#f2f6f1;cursor:pointer}}
button:focus-visible,button:hover{{border-color:#2f705d}}.actions{{display:flex;gap:8px;flex-wrap:wrap}}small{{color:#597067}}
@media(max-width:520px){{main{{padding:22px 14px}}section{{padding:16px}}}}
</style></head><body><main>
<header><b>零点图书馆　/　声音实验</b><strong>拒收样音 · 仅用于诊断</strong></header>
<h1>第一句中间停了多久？</h1>
<p>橙色区域从 {gap["start_s"]:.2f} 秒到 {gap["end_s"]:.2f} 秒，持续 {gap["duration_s"]:.2f} 秒。可以从头听，或从停顿前后开始播放。录音完整保留，未剪短停顿，未调整增益。</p>
<section><blockquote>{line}</blockquote>
<div class="row"><span>A01　·　原始读法</span><span class="pause">低电平区间　{gap["duration_s"]:.2f} 秒</span></div>
<svg id="wave" role="img" aria-label="实测波形与长停顿，点击可定位" viewBox="0 0 1000 200" preserveAspectRatio="none">
<rect width="1000" height="200" rx="8" fill="#eff4ef"/><rect x="{l:.3f}" width="{r - l:.3f}" height="200" fill="#fbe0c5"/>
<path d="M0 100H1000" stroke="#9bb5a8"/><path d="{bars}" stroke="#185948" stroke-width="1.2" fill="none"/>
<path id="cursor" d="M0 0V200" stroke="#a94819" stroke-width="3"/></svg>
<div class="row"><span id="position">0.00 秒</span><span>{length:.2f} 秒</span></div>
<audio id="sound" controls preload="metadata" src="data:audio/wav;base64,{data}"></audio>
<div class="actions"><button data-t="0">从头听</button><button data-t="{max(0, gap["start_s"] - 0.4):.2f}">从停顿前听</button>
<button data-t="{max(0, gap["end_s"] - 0.16):.2f}">听后半句</button></div></section>
<p>每 20 毫秒测一次均方根电平。标记区域连续低于或等于 −50 dBFS，区间总体约 {gap["rms_dbfs"]:.1f} dBFS。这里仍有信号。离线转写去标点和空白后与原稿相差 {report["edits"]} 个字，无法据此判断停顿是否自然。</p>
<small>本地单声道 · 24 kHz · 原长 PCM16 副本 · 不进入盲听、参考录音、训练或发布</small>
</main><script>
const sound=document.getElementById('sound'),wave=document.getElementById('wave');
function playAt(time){{sound.currentTime=time;sound.play()}}
document.querySelectorAll('button').forEach(b=>b.addEventListener('click',()=>playAt(Number(b.dataset.t))));
wave.addEventListener('click',e=>{{const r=wave.getBoundingClientRect();playAt(Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))*{length:.2f})}});
function mark(){{document.getElementById('position').textContent=sound.currentTime.toFixed(2)+' 秒';document.getElementById('cursor').setAttribute('transform','translate('+(sound.currentTime/{length:.2f}*1000)+' 0)')}}
sound.addEventListener('timeupdate',mark);sound.addEventListener('seeked',mark);
</script></body></html>"""
    return page.encode()


if __name__ == "__main__":
    path = OUT / "index.html"
    if sys.argv[1:] == ["--create"] and not path.exists():
        atomic(path, build())
    require(path.read_bytes() == build(), "diagnostic page drift")
    print("Diagnostic page and embedded WAV verified.")
