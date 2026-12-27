# R002 · 准备与授权核对

2026-12-23，Asia/Singapore。授权为 [D015](../../../state/R002.approval.json)，原申请 [R002.json](../R002.json) 冻结，重算一致。原计划中的 pending、planned 保留申请当时状态。执行结果读 STATUS 和真实批次。只处理本区原创 A01，每次只合成一个无参考请求，第一次就是首句测试。没有训练、命名真人仿声、跨区写入或上传权限。

## 共享主机

[探测记录](../../../state/local/machine_r002.json) 和 [D016](../../../state/DECISIONS.md) 约束同一台 62.54 GiB、无交换空间的主机。本区独立 systemd 用户 scope 已实测可读 memory.max=23622320128、memory.high=20401094656、memory.swap.max=0、cpu.max=400000/100000、cpu.weight=10。内核未向用户 scope 委派 I/O 控制器，改用进程 ionice idle，并实测为 idle。不给科研进程改优先级，不清系统缓存。用一个轻量监督进程读 /proc 与 cgroup。每次只运行一个推理进程，前者退出后才装入 ASR。保守限制包括装入模型和 ASR 的时间。内存快照是轮询，不能捕捉所有瞬时系统波动。硬限只作用于语音进程组。

## 上游代码及运行环境

- 固定 [代码摘要](../../../licenses/upstream.lock.json)，VG 5 份 Python 文件，标准 codec 3 份。以 AST 枚举模块级语句、导入、嵌套导入和调用，核查模型构造、处理器输入、逐帧采样、音频解码及文件读写和远端入口。VG 的 processing_moss_tts 在导入时修改 Transformers 的 audio_tokenizer 类型映射，处理器的 from_pretrained 默认允许远端代码并会自动找 codec。模型导入处理器异常会被上游捕捉。另有从路径读音频的 torchaudio.load 分支。
- 只允许校验后的两个本地包。固定 Qwen2Tokenizer，显式构造处理器，禁用归一化和参考路径，校验消息内原文、提示及空参考，检查处理器类型。固定本地 safetensors，CPU float32、eager、batch 1，关闭异步加载。Hub 离线，Python 审计钩子阻断 socket 连接、解析与发包。未调用上游自动远程处理器，未执行仓库安装脚本。此静态复核不证明所有依赖无风险。
- [隔离锁](../../../requirements-vg.lock) 含 42 个 CPython 3.12 Linux x86_64 适配 wheel。CPU torch/torchaudio 2.9.1+cpu 由 PyTorch 官方索引按 SHA256 验证，Transformers 5.0.0、safetensors 0.6.2、NumPy 2.1.0。pyloudnorm、SciPy 用于等响度与重采样峰值检查。离线安装报告和 wheel 在 state/local/r002。pip check 通过。ASR 使用此前独立锁和已核对的本地模型。
- [结构检查](../../../state/local/r002/interface.json) 只创建 meta 张量，未载入权重或生成音频。两份输入形状分别为 1×132×17、1×129×17。VG 的 343 个张量名和形状与表头相符，codec 的 1600 个张量名与分片目录相符。参数量分别 2,114,118,656 与 1,774,566,400。上游有 torch_dtype 弃用提示。正式装入前仍须全量摘要核对。

## 下载与断点

固定仓库、版本、文件名和大小。按 64 MiB 分段落盘，512 KiB 缓冲。预留 1 GiB 覆盖依赖、元数据、初测与传输开销。初期曾用独立队列预取分词文件及主模型，遇连接错误后主动中止并改成单队列，未开始模型推理。首次停止时文件描述符先于待写线程关闭，日志留有 OSError。恢复版先等当前分段退出再关文件。未改写初始账本。

[中断快照](../../../state/local/r002/interrupted.json) 与下载账本前缀的 SHA256 均固定。40 次未完成预留中，18 次已写入数据，保留每次整块计费，续传只取余下范围，共复用 537,395,200 B。22 次没有写入任何有效载荷，每次仍保守计 8 MiB 覆盖 512 KiB 在途块、6 MiB TCP 接收窗口和协议余量。释放 1,291,845,632 B 未使用的预留。计算结果属于预算记账上界估计，不是网卡精确流量。总限额保持 13 GiB，模型最终必须通过全部校验。下载失败与推理出错分别记账，任何一次模型运行错误都会终止该批。

## 检查入口

在语音根目录使用已锁定的隔离环境。日常恢复用 bash scripts/check_workspace.sh。模型文件完整性需要时再执行完整核验。scripts/r002_worker.py --interface 只验证结构。scripts/r002_batch.py 的一次性执行路径要核对 D015、D016 和批次目录，须经受限 scope，在 runs/casting/R002 已出现时禁止再启动。旧样音、旧日志、映射及批准记录均保留。
