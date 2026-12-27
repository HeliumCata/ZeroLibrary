---
name: voice-pronunciation
description: Maintain domain pronunciation lexicons, normalize scientific spoken text without changing original subtitles, and escalate ambiguous readings.
---

# voice-pronunciation

读取台本、CONTRACTS 和现有词典。识别缩写、人名、数字、单位、公式和中英文切换。生成候选读法、依据、适用领域/语言/上下文；区分音译、英文原读、逐字母读。不能猜测符号或将学术名词擅自翻译；需语料方确认歧义。词条审核后版本化，最长匹配与边界检查；保留 display_text、spoken_text 和 span mapping。模型特有拼音/IPA 放 adapter，不污染通用台本。回归同词不同上下文、多音字、数值、缩写，避免误替换与重复。输出词典变更、测试、未决读音 issue 和版本。

C021-v2 与 v2-re 区分 subtitle / text，参照 pronunciation/C021.md。上游限定的局部读法优先，不写入全局词典，台本差异按三件套核验，稿件状态为 REVIEW。正式人名口播前按总设定 §10、灯 §5.2 与人类批准版本统一读法。
