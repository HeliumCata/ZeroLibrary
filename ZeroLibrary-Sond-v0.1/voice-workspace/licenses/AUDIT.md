# 技术许可台账 · 2026-12-23

核对人为本区 Agent。范围为公开元数据、上游声明和本机隔离实验。**无人工发布、训练、配音身份或再分发批准。** [原文快照索引](upstream.lock.json) 给出精确 URL、只读本地快照位置与 SHA256。权重摘要来自 Hugging Face 固定版本的 LFS 清单，[Nano 子集](../config/nano.assets.json)、[ASR 子集](../config/asr.assets.json) 及 [R002 的 VoiceGenerator 与标准 codec](../experiments/2026-12-23/r002/RESULTS.md) 已做本机文件复核。

| 对象 | 可查依据 | 当前使用边界 |
|---|---|---|
| MOSS 主仓及 Nano 源码 | [主仓 LICENSE](https://github.com/OpenMOSS/MOSS-TTS/blob/6d24d68d3cb785c9ce8b627e18e1ae83c162c7f0/LICENSE)、[Nano LICENSE](https://github.com/OpenMOSS/MOSS-TTS-Nano/blob/dc75ef90620157bc73cd2950614c79b4eba3ee01/LICENSE)，均为 Apache-2.0 | 查阅接口，未执行远程 Python。若分发衍生代码，按条款保留许可、归属和修改记录，检查 NOTICE |
| VoiceGenerator、Local v1.5、Delay v1.5、TTSD v1.0 | [固定版本卡与摘要](../config/model_registry.json) 各自标注 apache-2.0 | 仅 VoiceGenerator 已本机实测，另三者未下载权重。没有确认具体教师输出训练、商业配音或真人相似性风险 |
| 标准 codec、v2、Nano 及 Nano ONNX codec | [标准](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer/blob/3cd226ba2947efa357ef453bcad111b6eafba782/README.md)、[v2](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-v2/blob/f6e20e543b33d2c252a7ef71bdf8aa71e5ff9169/LICENSE)、[Nano](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano/blob/6aa02b01e445cc585582cf0ba480bc3ea6c8dd68/README.md)、[Nano ONNX](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/blob/ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae/README.md) 分别核查 Apache-2.0 标记 | 本机使用 Nano ONNX decode_full 及共享数据，R002 另用固定版本的标准 codec 离线解码 |
| Nano ONNX LM 与 tokenizer | [ONNX 卡](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX/blob/1a901c370ea95b087bb36ed0b6e227c51c9801ef/README.md) 标注 apache-2.0。[原 PyTorch 卡](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M/blob/06763950eac213fec40672af7aed85b025716a59/README.md) 另有未附根 LICENSE 时暂勿再分发的提醒 | 限本地推理，项目源仓有 LICENSE，HF 权重仓未见独立许可证文件。保留各自条件，不打包传播。内置说话人、参考录音均未使用 |
| ASR | [Systran/faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small/blob/536b0662742c02347bc0e980a01041f333bce120/README.md) 标注 MIT；文件版本见 config/asr.assets.json | 本地无提示转写，不用于制备训练标签。无第三方上传和留存 |
| 后端 wheels | [Nano 锁](../requirements-nano.lock)、[ASR 锁](../requirements-asr.lock)、[VG 锁](../requirements-vg.lock)，本机 pip 元数据报告见 state/local/pip-{nano,asr}.json 和 state/local/r002/pip-vg.json | ONNX Runtime、faster-whisper、CTranslate2 标注 MIT，SentencePiece 标注 Apache-2.0。仅隔离自用。分发前逐件核查传递依赖、二进制和附随条款 |
| 本地输入、参考与 WAV | 用户本次指定 C021-v2 相关文件，语料区列为 REVIEW。另有本区原创句，具体 ID 见实验记录 | 只供内部试读和技术检验。无外部参考、无真人克隆、无角色签核，不发布，不训练，不交付到视频区 |
| 商用、训练、第三方 API、独立后端 | 未取得具体用途许可或服务条款快照。SGLang 与 vLLM 只读文档 | unknown，禁用。未来单独核实输出、参考授权、保留期限和付费范围 |

R002 先对 VoiceGenerator 和标准 codec 的 8 份 Python 快照做静态检查，再导入并离线执行固定版本。绕开默认自动远端处理器，禁用参考路径。代码审查、权重与依赖边界见 [准备记录](../experiments/2026-12-23/r002/PREFLIGHT.md)。本地拒收 WAV 只作技术诊断，未核实其他用途权利。静态检查不覆盖所有依赖运行行为。
