# 上游只读核对 · 2026-12-23

路径相对语音根的 `../..`（ZeroLibrary）。核查日为新加坡当地日期。下表均可读，版本与 SHA256 固定于 [sources.json](sources.json)。运行 `.venv/bin/python scripts/check_sources.py` 检查漂移，先复核差异再更新索引。未把原文写进跟踪区。

|相对路径|版本|核查范围|SHA256|
|---|---|---|---|
| `settings/零点图书馆_宵野間灯_完整人物设定_V3.5.1.md` | V3.5.1 | 正文 §1/5/6/9 | `4992d6d85a8677b4fbd690f453d06978738fbfb2559ceac38cc5803f8ef0c062` |
| `settings/零点图书馆_雨森栞_完整人物设定_V5.0.md` | V5.0 | 正文 §1/5/6/9 | `b32b1b66982a14d24735a2630979a4aec4165d05b11306d6bc4834a13dd1fd60` |
| `settings/零点图书馆_项目总设定_V1.0_人物设定整合版.md` | V1.0 | §0/4/9–12/16，整合新增规则待确认 | `051da518cbab6820fcf00429352c06b485399edb8eb784b0a8ef112264f4f9db` |
| `settings/零点图书馆_项目计划书_V1.0.md` | V1.0 | §6/7/12，工作默认 | `1f84bc9a8c37442b4338b6eecc0a2240222fc1cb2696d23f411fb96b9c31d0a8` |
| `ZeroLibrary-Corpus-v0.1/references/akari-bible.md` | V3.5.1 | 副本比对，字节一致 | `4992d6d85a8677b4fbd690f453d06978738fbfb2559ceac38cc5803f8ef0c062` |
| `ZeroLibrary-Corpus-v0.1/references/project-bible.md` | V1.0 | 副本比对，字节一致 | `051da518cbab6820fcf00429352c06b485399edb8eb784b0a8ef112264f4f9db` |
| `ZeroLibrary-Corpus-v0.1/references/shiori-bible.md` | V5.0 | 副本比对，字节一致 | `b32b1b66982a14d24735a2630979a4aec4165d05b11306d6bc4834a13dd1fd60` |
| `ZeroLibrary-Corpus-v0.1/AGENTS.md` | V0.1 | 职责与接口 | `b9258ebcf4818329fd8cc5ee21e202a7751212176631f07153534b6aa4ce5433` |
| `ZeroLibrary-Corpus-v0.1/docs/DATA_CONTRACT.md` | V0.1 | 职责与接口 | `f8fe0d2db84ca4d20f7aa258230c23d167d954c7d3efcb7442fb44b0a0463248` |
| `ZeroLibrary-Corpus-v0.1/docs/HANDOFF.md` | V0.1 | 职责与接口 | `56a91d05aefde272a4890f780ea44c6dc26567624ba6e62152a68e581d972529` |
| `ZeroLibrary-Corpus-v0.1/WORKSPACE.md` | 2026-12-23 | 当前试读版本及审核状态 | `d31665dc382e2240bc35a33b267cc9f482c33aea1cca46344bd2fb9e540b5ef3` |
| `ZeroLibrary-Corpus-v0.1/QUEUE.md` | 2026-12-23 | 当前试读版本及审核状态 | `9270f5110c1ed7a8e4d043fc0caf86beb4027ae00f9667bb799985be33246a6e` |
| `ZeroLibrary-Corpus-v0.1/reviews/C021.md` | 2026-12-23 | 当前试读版本及审核状态 | `f29fc7a20aa62ff0cf4b3cbb25cb41cf9fc15ea2f6929212a6dc369b54795bd6` |
| `ZeroLibrary-Corpus-v0.1/reviews/C021-v2-moss-ttsd.txt` | v2 | 仅本地开发试读 | `9d433dee8545d0fb9fda81149c8f3a39f1a63a74d19825313bb83da36f3475ac` |
| `ZeroLibrary-Corpus-v0.1/reviews/C021-v2-re-moss-ttsd.txt` | v2-re | 仅本地开发试读 | `e70e92df479cdd78d1c5199c4d55a70b15be1d48f0ccae415f1ad646b9a92119` |
| `ZeroLibrary-Corpus-v0.1/reviews/C021-v2-re.jsonl` | v2-re | 仅本地开发试读 | `5c40a6cc8083ab313940000444d18e918f6d8a0ae3c0b4627be6f563eb1da060` |
| `ZeroLibrary-Corpus-v0.1/reviews/C021-v2-re.md` | v2-re | 仅本地开发试读 | `f2c9b4812c526354742679592200ddd68fd1d20c490897831128e8fde9993e35` |
| `ZeroLibrary-Corpus-v0.1/reviews/C021-v2.jsonl` | v2 | 仅本地开发试读 | `a52bfeb9d4422cd2d9c86faa83e772fe07e750ac6231db1b7e982309a98dad69` |
| `ZeroLibrary-Corpus-v0.1/reviews/C021-v2.md` | v2 | 仅本地开发试读 | `46c80f6160adfb4ce0df1364c7617376d524c796a08894595de86a96cf74015a` |
| `zero-library-writing-v0.1/zero-library-writing/assets/episode-template.md` | V0.1 | 话轮及批准栏位，空模板 | `14ec61aa3aba13d53c4d043f36df36c48d80d13537b4f83398c735c956e7d6e8` |

- 总设定 §0/16 保留“已总体认可”与“新增整合待确认”的区分。声音以两人 §5.1 为依据。项目计划书早于正文整合，视觉 LoRA 里程碑未授权声音训练。
- 语料工作区的卡片交付协议针对撰稿检索。当前未找到已签核的语音生产 manifest。C021.md 指向 v2-re，即使稿内页眉仍为 v2。v2 与 v2-re 是同一开发家族，不得拆成训练与独测。不得复用 v1 限定的表演标注。台词、字幕、角色按实际行序只读接入。来源与用法见 docs/CONTRACTS.md。
- **missing** 视觉动作词表、视频工作区及可执行时间轴协议、production_spec.md、获准声音参考与独立发布签核。总设定 §9–11 的分轨、动作意图和样片目标不定义渲染合同。暂沿用本区提案，不写回上游。
