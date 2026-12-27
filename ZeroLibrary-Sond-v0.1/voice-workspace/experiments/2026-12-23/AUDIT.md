# MOSS 技术审计 · 2026-12-23

本页记录授权前的调查。VoiceGenerator 和标准 codec 的后续本机加载、停顿拒收和预算见 [R002 实测](r002/RESULTS.md)。

本轮核对以固定 revision 下的模型卡、配置、处理器和文件清单为依据。[注册表](../../config/model_registry.json) 记录模型、codec、代码精确版本和各模型卡链接。[快照清单](../../licenses/upstream.lock.json) 记录可回查的 URL、SHA256、全部权重分片与字节数，原始文本只在 state/local/upstream。未导入上游 Python，未执行安装脚本或服务，未下载大模型。运行证据见 [实测](RESULTS.md)。

## 架构、预算和入口

| 候选 | 主权重 B | codec B | 组合 GiB | 事实、条件与实施判断 |
|---|---:|---:|---:|---|
| [VoiceGenerator](https://huggingface.co/OpenMOSS-Team/MOSS-VoiceGenerator/blob/702ec467e43d4eb8c1ab48acc1de2f4c6455305c/README.md) | 4,228,278,872 | 7,098,461,728 | 10.55 | Delay，16 码本，24 kHz。Qwen3-1.7B 是骨干，safetensors 共 2,114,118,656 个 BF16 元素。文字描述入口，一次一条，R002 前不装载 |
| [Nano ONNX](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX/blob/1a901c370ea95b087bb36ed0b6e227c51c9801ef/README.md) | 671,640,614 | 90,555,125 | 0.71 | 全图与外置参数合计，双声道 48 kHz，16 码本，3840 samples/frame。实测仅下发无参考解码所需 8 件含分词器共 716,889,409 B |
| [Nano PyTorch](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M/blob/06763950eac213fec40672af7aed85b025716a59/README.md) | 234,693,095 | 87,922,568 | 0.30 | 小型权重仍需 torch/torchaudio 2.7.0、transformers 4.57.1 与远程实现。未装载 .bin，未从 ONNX 结果外推 |
| [Local v1.5](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Local-Transformer-v1.5/blob/d6c6076c164060c822fbc6ef9fce409cb5f99cc6/README.md) | 9,100,859,544 | 8,495,058,856 | 16.39 | 4,550,403,584 BF16，12 码本及 v2，48 kHz 双声道。独立角色生产备选 |
| [Delay v1.5](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-v1.5/blob/e67c3af90c539c7cd018ea9d11563b93126a5423/README.md) | 16,979,739,072 | 7,098,461,728 | 22.42 | 8,489,841,664 BF16，32 码本，24 kHz，对照组 |
| [TTSD v1.0](https://huggingface.co/OpenMOSS-Team/MOSS-TTSD-v1.0/blob/0afd55a6da1d3c8207da93ca2769298d5b202ddc/README.md) | 16,711,038,416 | 7,098,461,728 | 22.17 | 8,355,492,864 BF16，16 码本，24 kHz。保留上游带角色标识的 TXT 作为对谈研究输入，混合流不能当两条干声 |

按文件去重累加 .safetensors / .bin / .data / .onnx 的实际标称尺寸，排除 tokenizer 和代码，非运行内存。标准 [codec](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer/tree/3cd226ba2947efa357ef453bcad111b6eafba782) 和 [v2](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-v2/tree/f6e20e543b33d2c252a7ef71bdf8aa71e5ff9169) 为 F32。Nano 使用[专用 ONNX codec](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/tree/ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae)。不能把 Nano codec 代入 VoiceGenerator 来压低预算。无 GPU 预估，不按磁盘字节断言显存足够。

## 证据分级与反例

| 能力及测试条件 | 证据与判断 | 限制、反例与下一项检验 |
|---|---|---|
| CPU 无参考生成短中文 | local-test · demonstrated。固定四图和 SentencePiece，经 PyTorch 格式的 [无参考模板](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M/blob/06763950eac213fec40672af7aed85b025716a59/prompting.py) 构造 continuation；见 [输入分支](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M/blob/06763950eac213fec40672af7aed85b025716a59/modeling_moss_tts_nano.py#L529) 和 [图接口](https://github.com/OpenMOSS/MOSS-TTS-Nano/blob/dc75ef90620157bc73cd2950614c79b4eba3ee01/ort_cpu_runtime.py#L603) | 未使用浏览器样音、编码图或身份提示。ONNX 上层包装模块导入 torch/torchaudio 并有自动下载，改用本区独立 ORT 调用。只证明这组输入 |
| 同主机同 seed 重复 | local-test · demonstrated，仅 T035 两次字节一致 | 不同台词或 seed 会变声，不能断言同一说话人。跨机器和长段未知 |
| 每次解码都满足 PCM 范围 | local-test · contradicted。T037 两次、T004 一次越界 | 保留失败，不削顶后放行。若研究增益校正，另开实验保存原始 float、统一衰减并重新听检 |
| 逐字忠实与长轮次 | local-test · unknown。ASR 不一致需人工判别。[独立问题 #36](https://github.com/OpenMOSS/MOSS-TTS-Nano/issues/36) 描述中文长段节奏、漏字、重复风险 | 反馈未固定 revision，不能作发生率。T050 长句、异参考、长参考短文本、重复循环列入压力集，禁用该组做最终独测 |
| 描述音色、细微语气 | upstream-code · plausible。[处理器](https://huggingface.co/OpenMOSS-Team/MOSS-VoiceGenerator/blob/702ec467e43d4eb8c1ab48acc1de2f4c6455305c/processing_moss_tts.py#L267) 有独立 instruction，normalize_instruction 会清理方括号 | 字段能传入，是否按预期发声 unknown。统一 A01 改 seed，入围后 A08 同句换语气及异句同参考盲听 |
| Local / Delay 参考、停顿、发音 | author-demo · plausible。两模型卡有 pause 示例，Local 按处理器配置另取 v2，Delay 取标准 codec | 精确到采样点的控制 unknown。含否定、术语、中英切换、短停顿和长解释同条件测试，尾停只由编排层加入。量化与未量化同基线 |
| TTSD 独立干声与单轮重制 | upstream-code · unknown。角色标记支持整段文本，不足以证明可分轨 | 需与逐轮对照角色归属、漏读和局部重做影响范围，未确认前不做生产适配 |
| 训练入口 | upstream-code · demonstrated 仅限源码有入口。固定主仓 Local v1.5、Delay 与 Nano 的 finetuning/sft.py 分别在约 1003、519、196 行向 AdamW 传入 model.parameters() | 不推断 PEFT 支持或有效收益。正式运行前核查冻结集、梯度、预编码与独测；未下载训练数据，未启动训练 |

## 环境与独立后端

[主仓依赖](https://github.com/OpenMOSS/MOSS-TTS/blob/6d24d68d3cb785c9ce8b627e18e1ae83c162c7f0/pyproject.toml) 的 torch-runtime 指向 2.9.1+cu128、torchaudio 同版、torchcodec 0.8.1、Transformers 5.0.0，不能直接装在这台 CPU 主机。VoiceGenerator 示例提供 CPU float32 分支。获准后另建 CPU 环境，先锁 wheel、审完配置/模型/processor/codec 可执行依赖，将默认 trust_remote_code 与游动 codec 改为已审核本地固定快照，禁止网络回退。仅 FP32 参数估算约 14.49 GiB，实际 RSS 含加载副本、KV 和解码缓冲，尚未测定。

[独立 SGLang-Omni 菜谱](https://github.com/sgl-project/sglang-omni/blob/4a90ee4694125ae88887e0b7a834f08c0046a01c/docs/cookbook/moss_tts_local.md) 和 [vLLM-Omni 菜谱](https://github.com/vllm-project/vllm-omni/blob/925abfd3437c9ddd07f80ee26f891f091f173a60/recipes/OpenMOSS/MOSS-TTS.md) 均写有 Local v1.5，后者列出 CUDA/NPU 与 VoiceGenerator 路径。与主仓“唯一后端”的历史说法有差异。证据 independent · plausible，未验证实际安装、吞吐或兼容性。[Apple Silicon 实验](https://github.com/sgl-project/sglang-omni/discussions/2158) 的硬件、语种、批次不同，未套用其指标。云服务关闭。
