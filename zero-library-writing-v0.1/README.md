# 零点图书馆｜撰稿与会话素材框架 V0.1

2026-12-16；讨论及试用版，未经过实际节目 A/B 测试。解压后将 `zero-library-writing/` 放入支持 Agent Skills 的本地 Agent 的技能目录。具体安装路径依客户端而定。包内附三份项目原始 Markdown 的副本，未更改其正文；更新时以主创批准的最新版本替换。不要把外部限制授权的原始录音或逐字稿放进此包。

- `references/dialogue-style.md`：人物语言及自然交互规范。
- `references/corpus-design.md`：调研来源、语料准入、标注和检索设计。
- `SKILL.md`：撰稿/交互修订主流程及审批门禁。
- `assets/episode-template.md`：人类输入、科学母稿及稿件结构。
- `assets/card-template.json`：会话片段卡字段。
- `assets/interaction-cards.jsonl`：空的正式语料库；只有主创审批的许可明确片段才能进入。
- `scripts/retrieve_cards.py`：保守的标签检索器（不调用外部服务），无命中时明确返回空结果。
- `evals/benchmark.md`：预设压力测试与对照实验，尚未执行真实质量评估。

仅验证文件结构、检索脚本及基本门禁；不是已经验证有效的自然对话生成系统。第一阶段请先采集真实共读素材、完成黄金样本，然后试写 3–5 分钟片段。未有足够语料时不得声称语料增强已经生效。
