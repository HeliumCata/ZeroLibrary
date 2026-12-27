---
name: voice-model-research
description: Evaluate MOSS and alternate speech models, hardware, throughput, control capabilities, licenses, and optional fine-tuning with adversarial tests.
---

# voice-model-research

读 RESEARCH、QUALITY 与 model registry。优先实际接口和源代码，不直接接受作者 claim。记录模型/codec 参数、权重与运行时精度、后端、exact revision、许可，核验 remote code。区分字段存在、demo、独立 benchmark 与本地实测。先无训练基线，用固定合法参考和冻结台词比较身份、细微情绪、中英混合、长轮次、重制与重复循环；量化比较同一任务和后端差异。

按 policy 先小 smoke，记录实际峰值 VRAM/RAM、生成秒数、加载和墙钟、失败率、计费卡时；多卡不把单请求 RTF 当吞吐。对于 SFT/PEFT，先证明基线有待改善问题；核对真实训练入口、冻结模块、优化器与显存，独立测试集、消融、许可，提交预算/审批。禁止未批准全参训练。结果分类 demonstrated/plausible/unknown/contradicted；无实测注明。若收益不明确则保留基线，不因训练 loss 低即采用。

当前基线见 config/model_registry.json、licenses/upstream.lock.json 和 experiments/2026-12-23/AUDIT.md。先运行 scripts/check_audit.py 检验本地快照。remote code 审查须包括处理器嵌套加载的 codec。新 revision 另存清单，复查权重、分词器、配置、依赖和许可。不要沿用本轮许可或用同一家族的速度外推。只读审计不构成加载许可。
