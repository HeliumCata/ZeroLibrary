---
name: voice-direction
description: Translate an approved semantic script into model-agnostic render plans and backend-specific performance conditions; preserve technical wording and visual events.
---

# voice-direction

读 CONTRACTS、角色卡、发音词典和当前能力矩阵。校验台本批准与唯一 turn ID，保留原文和 hash。根据批准词典生成 spoken_text，记录 display->spoken 映射；遇数学/专业歧义回传语料方。区分声音事件与视觉动作；动作只产生时间锚点，不被 TTS 朗读。

以轮次为单位选择批准角色参考与表演锚点，映射 intent/tone/intensity/pace/emphasis/pauses 到 adapter。每项记录 exact/approximated/unsupported 及原因；没有实测支持不标 exact。关键停顿可由后处理精确插入，避免重复尾停顿。原生 Pinyin/IPA、提示、seed、模型版本独立存 compiled request。禁止把通用标签直接拼入模型文本导致被读出。输出可重跑 render plan、发音问题单、控制降级报告。若强制表演不可执行，标阻塞或请求替代，而非修改科学内容。

试读例外由 scripts/run_mock.py --corpus v2-re 严格限定。上游自带的 text 作为 spoken_text，按 JSONL 顺序保留稳定 ID 和 source_key。未指定的表演字段与 0 ms 仅填充开发 schema；不继承 v1 的表演标注。真实未批准剧本仍禁止进入正式生成。
