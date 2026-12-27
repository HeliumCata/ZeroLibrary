# 模型研究与成本规范

## 决策原则

MOSS-first。官方文档已提供 VoiceGenerator、Nano、Local v1.5、Delay v1.5、TTSD 等候选。不同 checkpoint/后端的能力不能互相外推。优先选择满足角色身份、台词准确性和细腻低强度表演的最小复杂度模型；不要以参数量、48 kHz 或官方榜单自动排序。

本次交接前复核（2026-12-22）：主仓库目前列出 Delay v1.5、Local v1.0/v1.5、Realtime 等架构的微调教程；纠正此前只优先考虑 Local v1.5 官方训练路径的狭窄判断。Nano 另有独立仓库。Local v1.5 文档明确其 codec 为 v2、12 RVQ 层、12.5 Hz 帧率、48 kHz 立体声；不保证任意 GPU 或精确风格控制。不要把这些架构参数当作实测表现。

## 初始实验路线

| 阶段 | 候选 | 需要证明 |
|---|---|---|
| 声音设计 | MOSS-VoiceGenerator，本地优先 | 角色原创、可区分、一致锚点；同提示多种子 |
| CPU/低资源 smoke | Nano | 能运行、可克隆测试参考，实际速度与内存 |
| 正式候选 | Local v1.5、Delay v1.5 | 中文中英混合、角色稳定、细微情绪、同条件重制 |
| 低显存 | 官方支持的量化/ONNX/CPU 卸载等 | 与原精度基线的发音及身份对照，吞吐和峰值显存 |
| 多角色 | TTSD | 对谈连贯、说话人归属、逐轮重制和独立音轨代价 |
| API 对照 | 官方当前可用模型 | 仅获准后；价格、许可、数据留存、voice_id、版本快照、指令能力 |
| 训练 | Local v1.5、Delay v1.5 等官方 SFT；PEFT 实验 | 零样本基线、收益消融、指令保留、泛化、许可 |

始终先跑最小路径，不并行安装所有环境。模型注册表 `config/model_registry.json` 是待验证清单；运行前补全 exact revision、model card、license、codec 依赖、文件大小、入口、能力矩阵。分开记录发布时的能力、当前部署代码和实际行为。任何 API 训练许可需独立确认。安全审查 remote code 与依赖锁；仅使用来源明确的原创/授权测试音频。

## 能力审计

对于每条能力记录：`claim`, `source`, `revision`, `condition`, `evidence_type` (upstream-code / author-demo / independent / local-test), `status` (demonstrated / plausible / unknown / contradicted), `counterexample`, `limitations`, `next_test`。官方字段存在只说明输入可传，不等于指令遵循。至少做：参考改变、同台词异语气、同语气异文本、复杂术语、低情绪强度、长段重复、同种子/不同种子、量化、长参考短文本、强情绪导致音色漂移。对不支持的表演要求显式降级或重制。

## 资源探测与预算

- P0 实测硬件，记录空闲/总显存、RAM、磁盘、CPU/平台、driver、torch/CUDA/精度支持；不根据卡型号推断可用显存。Mac/CPU 走实际支持后端，不假定 CUDA。
- 推理预算：`GPU小时 = 真实生成音频秒数 × 单GPU有效RTF / 3600`（串行时）；批量多卡直接记录 GPU 卡时 `sum(活跃或计费墙钟×卡数)`，不要拿单请求 RTF 当聚合吞吐。生成倍率 = 总候选秒数/最终采用秒数；同时记录下载/加载冷启动、ASR、对齐、失败重试、峰值 VRAM 和峰值 RAM。
- 本地费用 = 整机 kW × 运行小时 × 电价；云 GPU = 实际卡时 × 时租 + 存储/出流量等；API = 实际计费单位 × 报价。价格有效日期、货币、计费方式及失败是否收费必须注明。默认不付费。上轮的价格和显存估算只能作为预算假设，不是当前实测或报价。
- 规划参考（非验收）：30 分钟成品 × 3 候选 × RTF 1–3，单卡约 1.5–4.5 小时；24 GB 卡是否可承载 Local v1.5 需实测 codec、上下文和 workspace。训练与推理分开。全参 AdamW 状态成本显著更高，不能把 24 GB 视为可训练保证。先最小 smoke，超预算提交申请。
- 基准矩阵：同一真实许可参考、同一冻结台词、同一采样条件（不支持者说明）、相同 QA；区分首次加载、热启动、p50/p95 wall time、总有效 RTF、OOM/失败率、实际生成秒数。记录设备和实际并发。

## 训练实验协议（P5 后）

1. 先确定是否有问题值得训练；若零样本通过生产门禁则默认不训练。真实目标是身份一致、重制稳定或表演，不是训练本身。
2. 使用获批准、来源和许可证可追溯的音频；老师模型/学生模型/API 条款分开核实。每样本文本准确且表演标注可追溯。未经选角的候选、不同音色混合、评测文本、来源不明或 mock 禁止进入数据集。
3. 按文本家族、来源、生成批次与参考音频组隔离，防止相同句或近重复进入测试。建议逐步 5/15/30/60 分钟有效数据/角色（实验设计而非充分性结论），先跑最小有效实验。另保存原始音频与 codec 预编码数据，核验 codec/revision/声学格式。
4. 训练前实际审查入口、参数冻结、优化器、梯度、精度、激活内存、数据加载、可恢复 checkpoint 与输出路径。LoRA/QLoRA 不是已确认官方支持；需实现/验证训练模块覆盖、adapter 加载与合并、回归。
5. 训练计划有明确预算、预估时间与停止条件。必须先批准全参训练/付费；先少量步 smoke，记录 loss、数值异常、显存峰值、实际步耗时和 checkpoint，发现 OOM/NaN 停止并审计。
6. 比较未微调同基模、微调同基模，固定测试集，评估陌生台词、指令执行、声纹、自然度、听感、发音和长时稳定；不依据训练 loss 或音色相似度单独选模型。若改善未达到预设指标或回归严重则不采用。

## 上游入口（运行前核验，不直接执行未审代码）

- https://github.com/OpenMOSS/MOSS-TTS （模型与部署总入口）
- https://github.com/OpenMOSS/MOSS-TTS-Nano （CPU 候选）
- https://github.com/OpenMOSS/MOSS-TTS/blob/main/moss_tts_local_v1.5/README.md
- https://github.com/OpenMOSS/MOSS-TTS/blob/main/moss_tts_local_v1.5/finetuning/README_zh.md
- https://github.com/OpenMOSS/MOSS-TTS/blob/main/moss_tts_delay/finetuning/README.md
- https://huggingface.co/OpenMOSS-Team （权重、模型卡与各自许可）
- https://github.com/sgl-project/sglang-omni （后端/benchmark；核验当前支持版本）
- https://github.com/vllm-project/vllm-omni （后端；核验当前支持版本）
- https://platform.moss.cn/ （可选 API，默认不启用）

以上为本次核对入口与候选，不是锁定版本。每个真实实验补充 commit/model revision、访问日期与证据。Codex 原生配置参考：https://learn.chatgpt.com/docs/agent-configuration/agents-md 与 https://learn.chatgpt.com/docs/build-skills 及 https://learn.chatgpt.com/docs/agent-configuration/subagents 。
