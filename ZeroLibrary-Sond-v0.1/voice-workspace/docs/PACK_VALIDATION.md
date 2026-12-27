# 交接包自身的校验记录

2026-12-22，在生成本包的 Linux 文件环境中（非用户目标机）运行：

- `python scripts/validate_contracts.py`：通过三个 schema 元校验、episode/manifest fixture 和七项负例：duplicate turn、invalid speaker、out of range text span、fixture publication、timeline overlap、duration mismatch、relative traversal。
- `python scripts/preflight.py`：成功返回本环境 JSON，nvidia-smi 在该环境缺失。这不是目标机配置，也不证明 CUDA 或 MOSS 可运行。

未运行模型、未生成 WAV、未训练、未测试真实 Codex 发现机制。fixture 是静态合同样例，尚未实现完整 mock 流水线与正式文件/许可/审批校验。目标机应重新运行并记录实际证据。
