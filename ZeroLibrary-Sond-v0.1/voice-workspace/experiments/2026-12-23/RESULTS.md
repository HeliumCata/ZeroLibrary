# 首次本机冷启动 · 2026-12-23 新加坡时间

实际目录 `voice-workspace/`，此次无 Git 仓库或提交。核对 [固定来源](../../context/project/SOURCES.md)、[技术审计](AUDIT.md)、[许可台账](../../licenses/AUDIT.md)、[逐次证据](evidence.json)。证据路径的 folder 相对 runs/。输入源文件、试读原文与音频留在本机。未作人工听音、独立第三方复核、发布或训练。

## P0 与恢复

- 系统 python 别名缺失。首轮用 `python3 scripts/preflight.py --out state/local/machine_profile.json --probe-torch`，随后在 .venv 重跑。Linux 6.8.0-155-generic，Python 3.12.3，i7-13700K，24 逻辑 CPU，RAM 62.54 GiB，当时可用 49.72 GiB，磁盘空闲 578.33 GiB。lspci 只见 UHD 770，nvidia-smi、nvcc、FFmpeg、ffprobe、torch 均未检测到。CUDA、驱动、显存、GPU 精度和峰值均未知，本轮 CPUExecutionProvider，GPU 卡时 0。
- 默认 venv 缺 ensurepip，改为 `python3 -m venv --without-pip .venv`，通过宿主 pip 的 --python 以 wheel 安装到各隔离环境，未改系统和驱动。dev / nano / asr 分开锁版本和 SHA256。首次按 requirements-dev.txt 解析，补 Ruff。对已有环境逐一运行 `PIP_NO_INDEX=1 bash scripts/setup_env.sh dev`、nano、asr 及 pip check，版本一致。没有重建空机环境。
- 公开模型文件下载量按成功请求记账。Nano 716,889,409 B，ASR 486,212,372 B，合计 1,203,101,781 B。依赖及公开文档另留 268,435,456 B，合并占用 1,471,537,237 / 2,147,483,648 B，剩余保守额度 675,946,411 B。wheel 缓存约 128 MiB，下载总流量未逐包计量。日志 state/local/public_downloads.jsonl。付费、外发、训练均为零，本地电费未计。
- `bash scripts/check_workspace.sh` 见 state/local/checks.log。20 项资料（首次 19 项，补查写作模板后 20 项）、60 项上游快照、12 个模型文件、15 条记录均可回验。最初实测代码保存在 state/local/first-smoke-source/，便于复查格式化前的 adapter 哈希。

## P1 路径与失败保护

从根目录运行 `.venv/bin/python scripts/run_mock.py` 两次，随后依次加 `--corpus v2`、`--corpus v2-re`、`--corpus v2-re`。各 run 路径及摘要见 evidence.json 前五项。fixture 首次处理 2 轮，再跑 0 轮。v2 的 12 轮全部处理；v2-re 的 10 轮复用 5、重算 5，再跑全部命中。原始 JSONL、Markdown、TTSD 逐字核对顺序、角色与正文，字幕映射限制在相应版本。首次未涵盖 T038 数字读法，校验失败后比对原文修复。无原稿更改。开发占位时长不可用于估算节目时长。

三个 schema、静态示例及原有 7 负例通过。26 项 unittest 通过，包括修改单轮连带重算后续时间、尾停顿只刷新编排、超时三次后停止并复用成功轮次、错误文件 SHA256、缺角色、伪批准、未知控制与路径穿越。Ruff 检查和格式验证通过。两轮 mock 以 30000/1001 fps 投影，336000 样本约 210 帧，标记 consumed=false、UNAPPROVED_ARTIFACT。见 state/local/video-preview.json。只有本地模拟消费，没有外部视频 Agent 回执。

## P2 真实 CPU 烟测

每次独立进程，单请求，4 线程，无参考、无角色、无声线描述，非克隆。仅生成原创句及 C021-v2-re 开场三句。原生 48 kHz 双声道，解码 float 有限且非静音、所有幅值在 ±1 内才写 PCM16，逐字节回读核验。seed、采样、图版本、模型、文本、WAV 哈希和完整目录见各 run.json。技术失败保留统计和异常，未保存越界波形。各 ASR 报告以独立 asr-*.json 追加，原始 run.json 的 pending 是转写前快照。报告与 WAV 由哈希关联。

| 输入 | seed | WAV 秒 | 生成进程墙秒 | 核查结果 |
|---|---:|---:|---:|---|
| 原创 | 1223 | 3.04 | 2.26 | 转写少“天” |
| [T035](../../runs/sandbox/nano-f11ec43999254558b59bf09d44caddc6/sandbox.wav) | 1223 | 3.52 | 2.36 | MATCH |
| T004 | 1223 | 5.28 | 2.86 | 转写 3 处差异 |
| T037 | 1223 | — | 2.50 | 65 个采样值越界，拒收 |
| T037 | 1224 | 5.44 | 2.89 | 首词与繁简有差异，6 次字符编辑 |
| [原创](../../runs/sandbox/nano-7ceb0a0e07c44f678581580cf16467b5/sandbox.wav) | 1224 | 3.60 | 2.47 | MATCH |
| T004 | 1224 | — | 2.84 | 72 个采样值越界，拒收 |
| T037 | 1225 | — | 2.74 | 386 个采样值越界，拒收，停止 |
| T035 重放 | 1223 | 3.52 | 2.37 | MATCH，WAV SHA256 与首次相同 |
| T004 | 1225 | 5.52 | 2.89 | 在 / 再同音，1 次字符编辑，停止 |

10 次中 7 个 WAV 共 29.92 秒（含一次重复），6 个不同内容哈希，3 次技术拒收。合格文件的推理 RTF 中位数 0.294，口径为 LM 加 codec 耗时除以音频时长，未含校验、进程启动、加载、写盘、ASR 和失败。加载 0.843–0.888 s，10 次脚本内部累计墙钟 26.179 s，最大进程 RSS 1,370,091,520 B。短句小样不能估计连续长段、稳定音色或可用产能。

ASR 用 [faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)，CPU int8、中文、beam 5、温度 0、无提示。第一次 PyAV 19.1.0 的 open 不接受 metadata_errors；改由标准库读取 PCM，双声道均值、121 tap 低通、降采样到 16 kHz，再传数组。仅 NFC、去标点和空白，严格逐字符编辑距离。7 份中 3 份一致，只涉及 2 条不同文本。ASR 不区分同音的真实口播意图，繁简变化也会影响 CER。其余 4 份只标 REVIEW，不据此自动改字、判读错或批准音质。T004、T037 各已达初次加两次重试，本配置停止。

## 重现入口

仅在明确需要回归且有剩余预算时执行推理。下面为当日首个试读的命令形式，换用表中 case 与 seed 可定位其余条件。固定 seed 不能保证跨设备一致。

```sh
timeout 600 .venv-nano/bin/python scripts/nano_smoke.py --case C021-T035 --seed 1223
timeout 600 .venv-asr/bin/python scripts/check_smoke_asr.py nano-f11ec43999254558b59bf09d44caddc6
.venv/bin/python scripts/verify_runs.py
```

第二条示例指向当日已有 run_id，复测时应代入刚输出的 ID。历史核验只用第三条，避免重复执行。无批准资产、身份检测、词级对齐、音轨导出或试听排序。
