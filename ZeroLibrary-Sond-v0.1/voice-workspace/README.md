# 零点图书馆 · 语音工作区

从 [当前状态](state/STATUS.md) 进入。恢复时遵循 [AGENTS](AGENTS.md)、[首次交接](HANDOFF.md)、[项目定位](PROJECT.md) 和 [阶段门禁](docs/BOOTSTRAP.md)，再用 [voice-bootstrap](.agents/skills/voice-bootstrap/SKILL.md)。主创只需处理 [当前审核队列](state/REVIEW_QUEUE.md)。[决策记录](state/DECISIONS.md) 区分原文、实施与待审。

## 已能运行的路径

[冷启动实测](experiments/2026-12-23/RESULTS.md) 包含实际命令、失败记录、两段本地技术样音与时延。Nano ONNX 可在本机生成无参考短句。[R002 实测](experiments/2026-12-23/r002/RESULTS.md) 已用 VoiceGenerator 和标准 codec 完成一次 CPU 解码。[单句诊断页](runs/casting/R002/rejected/index.html) 标出被拒收的停顿。当前无合格角色候选，未通过声音身份、正式时间轴或视频交付门禁。

以下供维护 Agent 执行，工作目录为当前 README 所在目录。默认离线恢复不启动推理。

```sh
bash scripts/check_workspace.sh
.venv/bin/python scripts/preflight.py --probe-torch --out state/local/machine_profile.json
.venv/bin/python scripts/validate_contracts.py
.venv/bin/python -m unittest discover -s tests -v
```

本机为 Linux x86_64 / CPython 3.12。已建 .venv、.venv-nano、.venv-asr 和独立 CPU 环境 .venv-vg。只有环境确实缺失时才在核对预算后执行 `bash scripts/setup_env.sh dev`，按需替换为 nano、asr 或 vg。vg 仅从本区已核对的 wheel 目录离线安装。用宿主 pip 的 --python 隔离安装，只认 requirements-*.lock 中带 SHA256 的 wheel。禁止系统级安装与自动更换平台。若需要恢复权重，先用 `.venv/bin/python scripts/fetch_assets.py nano --verify-only` 或 asr，核公开预算与已有计费记录后再按需去掉 --verify-only。脚本仅接受已锁定的两组公开文件，不处理 R002。

## R002 只读恢复

授权已使用。恢复时运行离线检查，默认只核大权重尺寸并重算运行证据。需要重核权重时用低优先级、2 GiB 上限运行 .venv/bin/python scripts/verify_r002.py --full。共享内存约束和已测边界见 [D016](state/DECISIONS.md)。R006 尚在审核，scripts/plan_r006.py 只重算被审提案。任何试读决定都另行登记，旧批次不写回。

## 本地开发命令

```sh
.venv/bin/python scripts/run_mock.py
.venv/bin/python scripts/run_mock.py --corpus v2
.venv/bin/python scripts/run_mock.py --corpus v2-re
.venv/bin/python scripts/video_dry_run.py examples/render_manifest.fixture.json --fps-num 30000 --fps-den 1001
.venv/bin/python scripts/plan_casting.py
.venv/bin/python scripts/verify_runs.py
```

- run_mock 默认读取 examples/episode.fixture.json，或用 --episode 指定本区相对路径。C021 必须经 --corpus，按 [三份输入](context/project/SOURCES.md) 逐轮核对。终端返回唯一目录、摘要与缓存统计。每次在 runs/mock/ 产生 episode.json、plan.json、manifest.json、run.json。结果均为 fixture、draft。
- [视频交接草案](docs/VIDEO_HANDOFF.md) 的 dry run 只计算派生帧与拒收条件，不导出。plan_casting 输出待审批计划，绝不生成音频。verify_runs 复查首批已固定的真实和模拟运行。
- 真声测试仅按 [实测记录](experiments/2026-12-23/RESULTS.md) 与 [合成 Skill](.agents/skills/voice-synthesis/SKILL.md) 受限执行。ASR 不接收原稿提示。现有 Nano 入口仅接受本地白名单测试句，严禁将其当作两角色正式合成 CLI。
- 证据与评审见 [技术审计](experiments/2026-12-23/AUDIT.md)、[许可](licenses/AUDIT.md)、[评价规则](docs/QUALITY.md)、[盲听表](benchmarks/BLIND.md) 和 [接口](docs/CONTRACTS.md)。[架构说明](docs/ARCHITECTURE.md) 和 [模型研究规范](docs/RESEARCH.md) 含未来设计，执行事实以账本为准。

模型文件、源快照、环境与未发布产物由 models/、state/local/、.venv*/、runs/ 管理。此机未检测到 Git 工作树，不自动提交或推送。离开本机仅有小型证据索引时，缺失文件标记 missing，不能声称回验通过。
