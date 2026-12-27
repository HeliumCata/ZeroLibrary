# 零点图书馆语音工作区 · 2026-12-23

**P0、P1 通过。P2 已在本机跑通 Nano 与 VoiceGenerator。R002 一次执行权已使用，首句因长停顿拒收，另 5 条未启动。R006 待决定。** 当前没有已批准的声音、台本、训练数据或发布成品。授权记录见 [REVIEW_QUEUE.md](REVIEW_QUEUE.md)。

| 阶段 | 状态 | 本机证据与后续 |
|---|---|---|
| P0 | PASSED | [来源 20 项](../context/project/SOURCES.md)，[机器报告](local/machine_profile.json)，[模型审计](../experiments/2026-12-23/AUDIT.md)，[许可](../licenses/AUDIT.md)。无 Git 工作树，未初始化、提交或推送。缺视频执行协议，已记缺口 |
| P1 | PASSED | schema 与 7 原负例，首次 26 项 unittest。加入 R002 后的 [离线复验](local/r002/final-checks.log) 覆盖工程、音频、证据和依赖。fixture 与 C021 两版实际生成开发 plan / manifest，跨版本 5 命中、5 重算，热跑 10 命中。仅模拟时长，无发布权限 |
| P2 技术验证 | PASSED（仅限短句通路） | [实测记录](../experiments/2026-12-23/RESULTS.md) 与 [证据索引](../experiments/2026-12-23/evidence.json)。10 次真实生成中 7 次写 WAV，3 次因电平越界拒绝。7 次 ASR 中 3 次严格匹配，含 1 次重复。T004、T037 已达重试上限。无听感、身份、长段或完整节目结论 |
| P2 原创选角 | STOPPED · R002 | [本机实测](../experiments/2026-12-23/r002/RESULTS.md)，[停顿检查页](../runs/casting/R002/rejected/index.html)，[收据](../experiments/2026-12-23/r002/evidence.json)。栞 A01 解码 6.16 秒，0.84–3.24 秒低电平，转写 0/21 字差异。合格候选 0，灯未运行。申请 [R006](../experiments/2026-12-23/R006.json) 单独试完剩余 5 条 |
| G1 | BLOCKED | 等真实合格候选及人类签核，声音卡与 canonical 均未批准 |
| P3/P4 | BLOCKED | 缺 G1。已补[视频端交接提案](../docs/VIDEO_HANDOFF.md)，[本地帧投影](local/video-preview.json) 明确拒收 fixture。无真实对端、对齐、逐轨生产或交付 |
| P5、G2、P6 | TODO | 先验证未微调基线。无训练、试播、发布批准 |

## 恢复与下一动作

1. 在语音根目录按 AGENTS 和 [voice-bootstrap](../.agents/skills/voice-bootstrap/SKILL.md) 读账本，运行 `bash scripts/check_workspace.sh`。该命令不联网、不生成声音，单项失败会继续其余检查。不要在普通恢复时重下模型或重复失败的种子。
2. 比对状态变化。资料有更新时优先核差异和哈希，C021 的正文/字幕/双人文本必须同步才接入新版。若发现视频目录、接口或明确对端，按交接提案复核并标记实测范围。无回复且无变化时维持现状，避免制造无效试听。
3. R002 已按 D015–D017 封存。复核 private/batch.json、独立拒收诊断和收据，禁止补跑、重下或改写旧目录。R006 是未生效的新提案，只有主创明确批准后，按审核队列核对 SHA256、重新查共享主机资源和 D016 限额，使用新的执行目录。方案变动另行登记。核对 [发音问题](../pronunciation/C021.md) 和跨区接口不依赖该决定。
4. 每批使用新目录，保留旧 run.json、台本及音频哈希。记录新成功与失败到 experiments/ 日期目录和三份状态文件，不从对话推断批准。

## 本轮原始记录

`state/local/` 下有 preflight、pip 安装报告、下载账、上游静态快照、首次代码快照、smoke.jsonl、nano-smoke.jsonl、asr-smoke.jsonl、checks.log。初次 19 份来源后补查撰稿模板到 20 份。初期 ensurepip、字幕数字映射、PyAV 读取问题及处理见实测记录。工作区不向共享文件夹写回。

### 01:08 SGT 离线恢复复验

从启动目录 AGENTS.md 进入本区，离线检查 0 组失败。首批 15 条证据之外，单独复跑 v2-re 的 mock，10 轮命中、0 次处理；视频草案只读预览拒绝正式消费。见 [恢复运行摘要](local/final-recovery.json)、[帧投影](local/final-recovery-video.json)。输出 R002 与被审核文件逐字节一致，格式化前后 4 个 Nano 输入 token 序列、7 个 ASR 降采样输入均一致。未重复启动声学推理。

### 01:49 SGT · R002 封存后离线复验

[最终检查](local/r002/final-checks.log) 0 组失败。4 套环境锁、37 项工程单测、4 项独立音频测试、20 项来源、60 份上游快照、15 条早期证据及 R002 封存与诊断检查均通过。封存时重新核算完整权重 SHA256。普通恢复只核大权重大小，独立复核拒收 WAV、ASR 输入与停顿边界。8 份状态和说明文档的本地链接均可达。R002 与 R006 提案逐字节复算一致，R006 未授权、未运行。没有推理或下载进程需要续接。
