# 架构设计（目标态，不代表已经实现）

## 数据流

```text
审核台本 + 共享角色设定 + 发音词典
  -> ingest / validate / normalize (不可变输入与 spoken_text)
  -> director (角色、参考、韵律意图、事件；无模型特定语法)
  -> adapter (能力检测、控制映射、降级记录)
  -> candidate synthesis (有限预算、可恢复、独立轮次)
  -> QA (ASR、说话人、声学、试听；批准)
  -> alignment (字幕/词/可选音素及事件锚点)
  -> export (独立干声、时间轴、manifest、哈希)
  -> 视频工作区

voice design -> casting -> canonical reference + emotion bank
                                 |             |
                                 v             v
                             inference    dataset -> optional SFT -> benchmark
```

## 目标目录

```text
voice-workspace/
  AGENTS.md  PROJECT.md  README.md  HANDOFF.md
  .agents/skills/                  # 流程与复用规则
  .codex/agents/                   # 可选子 Agent 角色
  context/project/                 # 上游只读索引与批准副本（非私有内容）
  docs/                            # 架构、合同、冷启动、实验与 QA
  config/                          # policy、候选模型注册表、预算
  state/                           # 状态、决策、待审核；local/ 不跟踪
  schemas/  examples/              # v0.1 合同与 mock 示例
  characters/{shiori,akari}/
    VOICE_CARD.md
    canonical/                     # 人类批准声音+manifest；不可变版本
    casting/                       # 候选音色与盲听表
    emotion_bank/                  # 同一身份的表演锚点
    dataset/                       # 样本 manifest、split、许可、音频外部存储
    checkpoints/                   # 训练权重外部存储，版本索引可跟踪
  pronunciation/                   # 领域词典、读法、版本
  benchmarks/                      # 基准矩阵、冻结评测台本、结果
  src/zero_voice/                  # Codex 在 P1 起建立
    ingest/ director/ adapters/ synthesis/ qc/ alignment/ export/
  scripts/                         # preflight、验证、后续运行入口
  tests/                           # 合同、mock、回归、可选真实 smoke
  experiments/                     # run manifest、结论、成本；大产物不跟踪
  models/                          # 本地模型缓存或索引（权重不跟踪）
  runs/                            # 未发布任务、候选、错误、恢复
  exports/                         # 经批准的版本化交付（不覆盖旧版）
  licenses/                        # 权重/代码/API/数据各自许可记录
```

本包只创建必要骨架与若干目录占位，不伪造 `src` 实现。无新任务时不要批量创建空框架。

## 模块职责与技术约束

- Ingest：支持上游真实格式的 adapter；先校验 schema 与引用，拒绝重复 ID、路径穿越、未批准台本、无效 Unicode/空文本。保存原始输入及 hash。开发 fixture 单独标记。
- Pronunciation：规则词典与映射，按领域/角色/语言扩展；`display_text` 不变；`spoken_text` 为供朗读的纯文本，模型原生 Pinyin/IPA/pause 标签单独记录 `compiled_input`。不能静默改动术语含义。
- Director：把 intent/tone/intensity/pace/emphasis/pause/audio events 映射为版本化的 render plan；动作表情原样保留为事件意图；能力矩阵逐项报告 exact/approx/unsupported。强制停顿由后处理实现并避免重复插入。
- Adapter：最小统一接口建议 `capabilities()`, `prepare_reference()`, `synthesize(request) -> result`, `healthcheck()`；不可用时返回结构化异常。不能让后端 API 格式泄漏进共享台本。原生 prompt/模型版本/seed 保留。mock 明确独立后端，不允许发布。
- Synthesis：以 turn 为粒度，按角色共享参考、串行加载模型，有限候选及重试，按配置预算停止。cache key 含 text、导演参数、参考哈希、模型及 codec revision、后端、采样、词典/台本版本；非确定性结果仍保存唯一 run id。临时文件原子 rename，锁防止并发冲突。超时/空音频/OOM 分类处理，保留日志。
- QA：先廉价检查再 ASR/说话人/韵律，低风险重试自动化，不自动批准 canonical 或发布；候选排名与拒绝原因可解释。不能用相似度掩盖漏读或错字。
- Alignment：保留实际时长；优先 forced alignment 或 ASR 时间戳，标记粒度、置信和人工修订。未经对齐只提供 turn 级区间，不编造音素时间。视频动作锚点映射为实测时间或未解决状态。
- Export：保留 native raw，必要时从已批准源生成标准干声，建议交付 48 kHz mono PCM WAV（目标格式，须与视频工作区确认）；不加 BGM/环境混响，不破坏动态。以样本数为内部时钟；空白/尾停顿单独表示，避免浮点累计误差。角色轨可由视频工作区按同一时间线组装；可选输出等长角色 stems，禁止把混合对话当作独立干声。

## 生产模式

Draft：Nano 或临时 mock；不能用于正式发布。Production：批准的单角色后端及 canonical 版本。Research：TTSD、全参数 SFT、量化、API 对照；不得覆盖生产资产。TTSD 整段输出只有在独立音轨、台词忠实度和重制能力验证后才可进入生产。

## 运行和存储

同一 GPU 默认一次只运行一个重模型。环境隔离（venv/uv 或容器按本机情况），上游仓库与 revision 锁定，避免系统级安装。模型可使用显式授权的共享缓存以节省磁盘；记录路径与许可证。未经批准不打开云服务、传送角色音频或台本。`runs/` 和 `exports/` 是工作产物而非源代码；用外部备份或资产管理维护已批准音频、manifest 与 checkpoint。
