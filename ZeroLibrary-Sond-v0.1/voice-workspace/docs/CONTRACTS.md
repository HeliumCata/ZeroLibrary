# 跨工作区接口草案 v0.1

状态：提案，须与语料/视频工作区真实协议对齐。上位协议优先。JSON Schema 为可机器校验的交换格式；上游若用 YAML，解析后规范化为同一内部对象；保存原文、hash 和映射。所有路径为包内 POSIX 相对路径，禁止绝对路径与 `..`；校验解析后的真实路径（包括符号链接）。

## 输入：episode.schema.json

- `schema_version`、`episode_id`、`script_revision`、`approval`：稳定标识与上游批准引用；fixture 明确标记。正式作业必须同时验证批准记录，而非仅信任一个字符串。
- `turns[]`：按时间顺序，`turn_id` 唯一、不可因重新排序而改变；`speaker` 固定 ID；`display_text` 原稿；`spoken_text` 可由发音系统产生，必须记录词典版本与转换，不覆盖上游原稿。
- `performance`：intent/tone/pace/intensity/emphasis/pauses；是导演意图，不是声学保证。强调使用原始 `display_text` 中的字符范围（Unicode code points, 0-based, end-exclusive）；同样表述重复时也可定位。适配器无法精确定位则记为 unsupported/approx；不能声称重音执行成功。
- `visual_events[]`：表情/动作与语义锚点；不直接朗读。`audio_events[]`：可听的叹气、轻笑、呼吸等；另行合成或使用批准素材。每个 event ID 在同一 turn 内唯一。`anchor` 是 `turn_start`、`turn_end` 或 `text_span`；后者需 start/end。发音转换需维护 display->spoken 映射，无法定位必须保留 unresolved。
- `pause_after_ms`：轮次后显式停顿，默认由音轨编排层精确实现。模型内部的停顿提示只用于轮次内的语义节奏，避免重复添加尾停顿。

## 输出：render_manifest.schema.json

建议交付 `exports/<episode_id>/<script_revision>/<render_revision>/`（不可覆盖）。

```text
manifest.json
turns/U001.wav
turns/U002.wav
alignment/                       # 可选词/音素明细，未验证则无
stems/                           # 可选 shiori.wav, akari.wav
qc/                              # 可供下游审核的报告
```

- 所有时间使用 `sample_rate_hz` 下整数 sample，区间 `[start_sample, end_sample)`。`duration_samples = end_sample - start_sample`；尾停顿不计入 WAV 内语音区间，下一 turn 从末尾+尾停顿开始。初始不支持重叠，若需要抢话须另行扩展协议；尾部静音计入 episode 总长度。对于 48k 目标，500ms=24000 samples。对每段样本独立使用一致舍入规则，累计整数时钟。
- 每条音频记录独立 WAV 的包内相对路径、SHA256、speaker、参考版本、模型 revision、run_id、QC 与实际样本数。生产禁止 fixture/mock、缺音频/hash、未批准 turn。实际 WAV 帧数/采样率/通道与 manifest 一致。
- 输出原稿与朗读文本、停顿、事件映射、可选对齐明细。`alignment_level=turn` 不可宣称逐词或逐音素；未对齐锚点 `sample=null, status=unresolved`。视觉系统消费意图与已解析事件，不解析模型内部标签。
- 生成参数与上游输入 SHA256 进入 run manifest。所有真实输出写入后再验证文件哈希；缓存命中仍保留引用。发布前回读 manifest 做路径与跨字段检查。
- `artifact_kind=fixture`/`status=draft` 仅用于开发；示例使用 null audio/hash 以免误认正式配音。正式输出需 `artifact_kind=real, status=approved`，已批准 upstream revision 与 approval_ref 均可查。最终发布权限属于项目负责人。

## 发音词典

`pronunciation/lexicon.json` 是初拟共享格式：每条记录原词、读法、语言、作用域、来源、审核状态。只采用批准读法，最长匹配且避免子词误替换；缩写、变量和公式读法依上下文，歧义不得盲目替换。将 spoken_text 与模型专用 IPA/Pinyin 标记分开。例：字幕 `TDDFT`，朗读 `T D D F T`；字幕 `300 K`，朗读 `三百开尔文`。不强制所有英文术语翻译为中文。

## 回传

语音方发现台本错误时生成 issue（episode/turn、原文、问题类型、证据、建议、阻塞程度），由语料方批准修改；不自行改科学表述。下游拒收时保留旧出口，创建新 render_revision。变更 schema：保留旧版本，给出迁移和向后兼容测试，经跨区批准再启用。

## 2026-12-23 本区兼容实现

v0.1 schema 未改。位于 src/zero_voice/ 的实现只生成开发 fixture。真实 WAV 的路径、帧数、采样、声道和摘要可校验。real 最终拒绝，待生产接入可独立查验的台本签核、声音身份、许可、对齐、质检和发布记录。视频脚本是只读元数据投影，不能执行授权。

语料区正式检索卡片的交付接口与 C021 试读任务各自独立。C021 仅限用户指定的 v2、v2-re 开发稿。调用 scripts/run_mock.py --corpus v2-re 时，核查三份锁定输入、标题与场景隔离、行序和 S1/S2。turn_id 原样保留，JSONL 的 subtitle 进入 display_text，text 进入 spoken_text；TTSD 角色标签只用于核对。上游没有给出的 performance 暂填 unspecified、强度 0、pace normal、轮后停顿 0 ms、事件空数组，均为 schema 占位，不推断真实停连。source.jsonl 为原始字节，source-map.json 保存三份摘要与源行、section、source_key。script_sha256 指向适配后的 episode.json，实际批准状态为 draft。

发音层显式 spoken_text 优先。映射使用原文 Unicode 码点半开区间，差异区为字符串对齐，不代表实测词级时间。未提供读法时只替换匹配作用域与语言的批准词条，proposed 出现在 plan.issues。模型命令与视觉动作不进入编译正文。mock 表演控制逐项列 unsupported，required 停顿不可满足时保留失败计划并阻止 manifest。

重跑始终有独立 run_id、计划、manifest 与脚本摘要。缓存按每轮请求的规范 JSON、发音层版本及内容、表演、角色、适配器、模型/codec/参考/采样等字段寻址。整稿修订号存于清单，不纳入单轮合成键，以便跨稿保留未变的轮次。纯视觉和尾停只更新编排。有变更时重建绝对时间轴，内容文件加锁并原子写入。模拟时长为每个朗读码点 0.2 秒，只用于检查相对失效与整数计算。所有实际输出需独立审核，禁止据此排片。
