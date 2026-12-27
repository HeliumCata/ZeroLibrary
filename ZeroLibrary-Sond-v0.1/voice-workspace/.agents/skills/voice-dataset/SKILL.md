---
name: voice-dataset
description: Create, audit, deduplicate and version licensed synthetic character speech datasets and emotion reference banks.
---

# voice-dataset

前置：批准 canonical、已核验来源与训练权利、预算。读 QUALITY 与 RESEARCH。按平静对谈/专业解释/思考/疑问/轻度兴致等覆盖计划选文本；不强行均衡极端情绪。由固定参考生成候选，逐条检查文字、身份、表演、音质。保留原始 WAV、转码条件、来源与许可、model revision、seed、hash、label、QC。未批准候选、实际漂移、标签不符、mock、未知许可拒绝。

按文本家族、参考来源、生成批次分组去重和 split，避免近重复、测试集泄漏。冻结 held-out test 后不用于筛选。情绪参考库与训练集均版本化；不要假设教师的生成缺陷会被学生消除。输出数据 manifest、split 索引、数据分布、拒绝率/原因、授权与覆盖缺口、预计成本。训练前验证 codec 预编码与模型版本相容。
