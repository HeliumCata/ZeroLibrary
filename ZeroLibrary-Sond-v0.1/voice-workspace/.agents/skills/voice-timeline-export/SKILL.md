---
name: voice-timeline-export
description: Build and validate role-separated dry audio, sample-clock manifests, subtitle alignment and Live2D event anchors for the video workspace.
---

# voice-timeline-export

读 CONTRACTS，先确认视频工作区实际协议。仅用真实通过 QA 的批准音频，保留 raw，按双方批准格式转码干声。内部整数 sample clock，按实际 WAV 帧数算 turn start/end、尾停顿、total；无重叠默认。重制后重算后续时间轴，不覆盖旧 render revision。

有 forced alignment/ASR 证据才发布 word/phoneme，只有 turn-level 则如实标记。将视觉/音频事件映射到验证时间点；无法定位标 unresolved。不能伪造音素或把混合 TTSD 输出当独立轨。导出 manifest、独立 turn WAV、可选 stems、对齐和 QA 引用，校验路径安全、sha256、采样率、声道、样本数、上游批准和事件一致。真实生产批准门禁失败不得发布；fixture 只能开发。交付时记录格式、版本、下游兼容、限制和可恢复路径。

## 无对端时

以 docs/VIDEO_HANDOFF.md 为交接请求，运行 .venv/bin/python scripts/video_dry_run.py examples/render_manifest.fixture.json --fps-num 30000 --fps-den 1001 检验本地帧投影和拒收。fixture-preview 不能作为视频方已接收。找到明确的实际视频工作区后，先只读核其 AGENTS、生产协议及样例，再记录版本、摘要、差异和对端实测回执。没有实际协议不自动修改共享字段。
