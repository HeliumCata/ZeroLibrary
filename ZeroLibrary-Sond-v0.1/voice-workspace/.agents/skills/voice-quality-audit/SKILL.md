---
name: voice-quality-audit
description: Audit speech quality, character identity, pronunciation, control fidelity, benchmark claims and release gates independently.
---

# voice-quality-audit

读 QUALITY/CONTRACTS。优先独立复核，不能为让测试通过而改评测或删失败样本。检查批准、许可证、可解码与哈希；ASR 对照 spoken_text、重点术语/数值人工核对；speaker embedding 用开发集校准，确认角色串音与漂移；检查音频异常、F0/节奏、指令降级。不能以自动分数代替盲听或科学准确性判断。

对模型实验检查 held-out 泄漏、同条件基线、样本量、反例、成本统计和实际产物；明确哪一层证据支持结论。逐 turn 记录门禁、评分、证据与失败原因。仅筛查自动化，canonical 和发布必须人工批准。输出 qa report、拒绝/重制清单、问题单、review queue 及未验证事项。

## 证据复核

使用 .venv/bin/python scripts/verify_runs.py 比对历史摘要、重读真实 WAV 并从本地 ASR 原始结果重算距离。区分生成尝试数、有效文件数、去重后哈希数和不同文本数。未试听的 ASR MATCH 只作技术证据。疑似同音字、繁简或口语省略见 pronunciation/C021.md，禁止通过替换参考文字制造一致。

对 R002 用 .venv/bin/python scripts/verify_r002.py 重算录音、ASR、盲听页和计费凭据。普通恢复只核大权重大小，怀疑内容漂移时在低优先级限额下加 --full。原始浮点、原生 WAV 与匿名等响度副本分别核对。盲听副本仅用于研究。严格转写不合者只做逐字听校，保留原假设与改判依据。F0 粗估和四倍插值峰值只能辅助定位，不能据此批准音色或替代身份测试。
