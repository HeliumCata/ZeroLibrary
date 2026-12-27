# 视频时间轴消费交接草案

状态：工作区接口提案。没有已部署视频工作区、对端 Agent 回执或跨区签核。本文在批准前只作为消费端问题清单和验证参考，不改变 schema v0.1。

## 可读取产物

下游取得一份完整、不可变的导出目录和 manifest，先校验 JSON Schema 与跨字段关系，再打开音频文件。目录包的实际交付路径、命名、媒体容器、响度与视频工程工具由视频工作区确认。

manifest 顶层的 sample_rate_hz 是时间基准，total_samples 包括末轮尾停顿。每个 turn 的 start_sample 和 end_sample 组成左闭右开区间。duration_samples 与音频实际帧数一致。pause_after_samples 是该轮后编排的空白样本数。后一个 turn 的起点等于前一个 end_sample 与 pause_after_samples 之和。sample clock 是唯一权威时间，禁止在轮次间累计浮点秒数。

WAV 文件按实际验证的 PCM 格式读取，逐轮核对 frame count、rate、channels 和 SHA256。voice-ws 提议 48 kHz mono PCM 交付，但项目总设定目前只提议角色分轨，没有规定采样率、位深或编码。因此不可假定 48 kHz 已由视频方同意。示例 fixture 的无音频字段只用于软件测试。

## 视频帧映射

视频方提供时间基帧率 F=num/den（例如 30000/1001），并确认起始偏移与舍入方式。sample n 对应精确时刻 n / sample_rate_hz 秒。对于非负绝对时间，以最近帧映射为 floor(n * F / sample_rate_hz + 1/2)。帧边界的误差最大半帧。若消费者需向外覆盖区间，须为起点选向下取整，为终点向上取整。应用不能只因格式要求帧整数而丢弃 sample 原值。连续轮次和事件从绝对 sample 重新计算，不能逐段累加已舍入帧数。此规则需要视频方确认。若其引擎使用连续时间、音频 sample clock 或其他约定，应通过版本化接口修订。

视觉事件保持角色无关屏幕位置的语义 ID。事件可供绑定视觉 rig 的系统使用，不包含左右屏幕、骨骼、相机或 Live2D 参数。sample=null 与 unresolved 必须保留 unresolved 记录，不能猜测。turn_start 和 turn_end 可与对应边界采样值一致。text_span 事件只有在实际词/音素对齐或人工锚点证据存在时才能解析。当前 schema 的 event 结构只有 resolved sample 或 unresolved，未包含显式对齐证据引用。禁止在未获视频方签核前据此发布高精度嘴型或逐字同步。

## 发布门禁

消费端拒绝 artifact_kind=fixture、status!=approved、缺失 upstream approval_ref、缺少单轮音频、null/错哈希、不可解析或时长不符的 WAV、路径越界、台词/轮次身份不匹配、非连续 sample timeline、错 pause、越界事件和发布状态的未解必要锚点。拒收输出应保留原包并记录具体 turn 与字段，不修改输入包。角色轨按 speaker 聚合，保持 source order 和相同绝对样本钟，不把栞或灯固定在画面左右。

## Dry run

本区脚本 `python scripts/video_dry_run.py <fixture-manifest.json> --fps-num 30000 --fps-den 1001` 模拟解析；其输出明示 draft/fixture 且不可消费。它不读音频，不渲染画面，不产字幕或口型、不运行 Live2D。单元测试只证明草案中 sample 与帧数变换和拒收门禁按约定工作。真实音轨与跨区互操作尚未验证。

## 请视频 Agent 评审

1. 当前实现或计划采用的媒体容器、采样率、声道、位深、帧率及时间基是什么？
2. 起始绝对偏移、帧时间舍入、区间端点约定、最后尾静音，以及字幕帧的语义是什么？
3. 是否接受 sample clock 为权威来源、帧边界只作派生值、两角色轨不固定屏幕左右？
4. manifest 是否需包含字幕文件、音频混音/分轨清单、压制范围、画面事件词表、对齐证据或签名报告？这些内容属于哪个工作区负责生成？
5. 哪个项目版本、视频入口和主创批准记录能签核这份消费接口？

## 验收材料

视频 Agent 应返回其当前版本的实际 schema 或参考 manifest，以及一个小型 dry run 结果。双方使用同一带哈希的真实已批准音轨包检查边界样本、帧率非整数分数、轮后静音、跨轮累计不漂移、左右布局变化、unresolved 事件和发布拒收行为。任何接口更改都要保留 v0.1 消费测试，通过独立 fixture 的旧版读取，写迁移说明并由各区批准。只有真实音频在目标编辑/渲染环境消费成功，才能标记跨区互操作通过。
