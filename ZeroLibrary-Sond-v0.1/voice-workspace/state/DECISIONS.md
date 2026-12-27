# 决策记录

记录格式：ID / 日期 / 状态 (proposed, accepted, superseded, rejected) / 决策与依据 / 影响 / 批准记录。以下区分项目已表达方向和本包初拟决策。

| ID | 状态 | 决策 | 来源/约束 |
|---|---|---|---|
| D001 | accepted-direction | 首选 MOSS-TTS 生态 | 用户明确认为该生态合适；不等于批准具体模型 |
| D002 | accepted-direction | 独立语音工作区、模型驱动结构台本 | 项目既有分区与用户要求 |
| D003 | proposed | 默认按轮次合成，TTSD 研究对照 | 便于重制和 Live2D 对齐 |
| D004 | proposed | 零样本基线优先；微调可选 | 降低成本并避免假设训练收益 |
| D005 | proposed | v0.1 JSON 合同、48k mono PCM 交付、整数样本时间轴 | 须对齐已有跨区协议 |
| D006 | proposed | 资源默认付费0/不外发/公开下载2GiB/烟测10min | 冷启动保守保护，须用户调整大任务预算 |
| D007 | proposed | 原创声音设计、人工批准 canonical | 不擅定声音人设，避免未授权仿声 |
| D008 | proposed | `.agents/skills/` 与 `.codex/agents/` | 采用 Codex 原生仓库配置，低版本可降级 |

不要把 proposed 自动改 accepted；有上位文档支持或用户明确批准后引用证据。运行规则中的保守保护在未调整前照常执行。

## 2026-12-23 · 本区实施记录

以下均为资料核对、已执行工程选择或待审建议。D001–D008 保持原状态。

| ID | 状态 | 决定、依据、影响 |
|---|---|---|
| D009 | verified-source | 当次用户指明 settings 与 C021-v2 系列。settings 原件与语料 references 三份摘要一致。总设定 §0、§10、§16 及各人物 §5.1 已有定性音色方向，取代早期泛化假设；新增整合规则、候选声卡和姓名读法保持待定 |
| D010 | implemented-local | 依据 C021.md、QUEUE、WORKSPACE 和正文 SHA256，v2-re 是当前试读，页眉仍写 v2。v2 留作历史对照。S1 栞、S2 灯；按 JSONL 行序，subtitle→display_text，text→spoken_text。两稿与 C020 同属开发家族。只做本地试读，未签核，未修改上游 |
| D011 | implemented-local | 无 NVIDIA 设备证据，采用已锁定的 Nano ONNX 四图无参考推理，跳过有默认音色及自动下载行为的入口。ASR 独立安装，由本区读 PCM 后传数组。该结果不能指派角色身份，不能扩展到 TTSD 或训练。见 experiments/2026-12-23/RESULTS.md |
| D012 | implemented-local | mock 使用整稿不可变摘要追溯，缓存对各轮实际请求及适配器、词典版本寻址；纯尾停/视觉修改只重算编排。生产与任何无可核验签核的 real 清单均拒绝。真实资产验证与签核查账仍待后续阶段 |
| D013 | proposed | 视频方缺失，按用户允许安排本会话协作 Agent 补消费侧草案及拒收测试。在授权目录无可确认的视频工程与接收 Agent，未向身份不明的线程投递。docs/VIDEO_HANDOFF.md 不替代双方协议，不改 D005 |
| D014 | superseded by D015 | 仅为一次 VoiceGenerator 设计申请额外下载，范围以 R002 摘要为准。提案时尚未批准，原付费、外发、训练和默认下载策略原样有效 |
| D015 | accepted · 2026-12-23 | 主创在本会话明确答复“批准 R002”。D014 提案生效，仅本次，原申请 SHA256 `d10e96be597f5ca710a0da8c19d2fa13f630867920175798a7b35fd22839e233`，见 [授权凭据](R002.approval.json)。额外公开下载最多 13 GiB、磁盘 24 GiB，CPU 单进程 A01 六个请求共最多 600 秒。禁止外发、付费、训练，不授予 G1。默认 policy 不变。 |
| D016 | accepted · 2026-12-23 | 用户提醒本机同时有科研任务。语音侧主动让出资源，仅管理本区进程。R002 整机 MemAvailable ≥44 GiB 才启动，低于 24 GiB、工作进程 RSS 达 20 GiB，或十秒压力 some ≥1% / full ≥0.1% 即停。每 0.25 秒采样。cgroup 高水位 19 GiB、硬限 22 GiB、禁交换、CPU 400%、低权重、nice 10、空闲 I/O。推理和 ASR 串行，计入同一 600 秒。阈值是此次共享主机上的工程决定，后续批次重新量测。 |
| D017 | recorded · 2026-12-23 | R002 首条完整解码后在本轮设置的异常停顿筛查中失败，按原条款停批。仅诊断 ASR 为 0/21 字差异。原始浮点、未裁剪 WAV、停顿检查与失败信息见 [实测](../experiments/2026-12-23/r002/RESULTS.md)。拒收片段不进盲听、参考、训练或发布。不得复用一次性审批。 |
| D018 | proposed · 2026-12-23 | [R006](../experiments/2026-12-23/R006.json) 只含尚未执行的五条。拟将可解码但含异常停顿的单条拒收和整批运行错误分开处理，保持单条质量标准。尚未获准，不启动。 |
