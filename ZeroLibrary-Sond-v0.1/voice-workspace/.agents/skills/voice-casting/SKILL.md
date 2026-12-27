---
name: voice-casting
description: Design and audition original Shiori and Akari voices, create canonical reference candidates, and prepare a blind human casting decision.
---

# voice-casting

输入：实际人设正文、VOICE_CARD、许可明确的 VoiceGenerator、预算、统一试听文本。读 docs/QUALITY.md。将人物语用特征转换为可听特征，不模仿真实声优或擅改人设。先为每角色生成少量同文本多 seed 候选，按预算扩展；避免同描述生成的多个不同身份被视为同人。

每候选记录 id、文本、提示、模型/codec revision、seed、WAV、hash、许可、成本。先自动筛掉错误文本、音频缺陷、显著漂移，再盲听选角排序。对入围音色生成同身份中性/解释/疑问/迟疑等参考；测试中英文发音与同音色跨文本，不承诺情绪解耦。输出盲听音频和对照表（角色、匿名候选、特征、问题），不自动选定 canonical。提交 G1 人工审核；批准后版本化、不可覆盖地保存 canonical 和声卡，更新 state。未批准候选只能作为研究素材，不能进入训练。

## 回到本地选角

按两份声卡和 benchmarks/BLIND.md 工作。scripts/plan_casting.py 只重算历史提案，审批状态读 state/REVIEW_QUEUE.md。R002 只覆盖 A01，首句计入六条和 600 秒。同批次不得再次生成。Nano 无条件样音不进入选角。

有 runs/casting/R002/blind/index.html 时只给听者匿名页面或其中的匿名音频。听者确认前不披露种子和制作顺序。记录反馈到独立评审文件，保留批次与匿名编号，核对 private/key.json 后关联原件哈希。逐字复核项先解决读音疑点。保留某个编号只触发同身份跨文本验证的准备，不等于 R001。先核参考授权、实际支持参考的后端及资源，再进入下一批。

R002 的实际结果为 STOPPED，只有 rejected/ 下的诊断副本。当前没有匿名候选。R006 需核 state/REVIEW_QUEUE.md 和 D018，scripts/plan_r006.py 只重算提案。若获批准再用独立目录和执行器，不能把 R002 的批次名、错误策略或权限复用到新批。
