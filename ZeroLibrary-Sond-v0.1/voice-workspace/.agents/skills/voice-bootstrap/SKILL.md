---
name: voice-bootstrap
description: Initialize or resume the Zero Library voice workspace, check local resources, reconcile upstream project documents, and execute bootstrap milestones without unnecessary human input.
---

# voice-bootstrap

读 AGENTS、PROJECT、BOOTSTRAP、状态三文件。核对 git 状态，保全已有修改。运行 preflight；只读定位已授权总设定、角色/语料/视频协议，记录 source path/hash/version。核对当前上游代码、许可、模型权重/codec 大小与当前机器资源。不要改驱动、系统 Python 或项目外文件。按 policy 预算只做最小可行 smoke；若下载超限，准备一条清晰资源审批，继续离线 mock。

P1 实现小型垂直切片，运行 schema 和负例、重试/缓存/局部失效测试。若无 GPU 仍完成合同、测试、选角文本。真实 smoke 只能用合法测试音色，不将 mock 或候选当作角色定稿。每个里程碑写状态和证据。输出：machine profile、来源索引、环境锁、模型计划、真实测试结果、唯一 REVIEW_QUEUE。

## 已接管工作区的恢复顺序

- 从启动目录进入 voice-workspace，读三份账本与 README，先看上一批失败和已有审批，随后运行 `bash scripts/check_workspace.sh`。它离线核依赖、来源、历史 run、模型及测试，允许单项失败后继续。读取真实错误，不把缺本机权重等同于历史运行从未发生。环境、硬件或预算有变再独立运行 preflight。
- 新工作树不得重建或覆盖原目录。上游语料只比对 context/project/sources.json 指定的路径。检测变更时按实际差异更新证据，保留旧指纹和 run。状态页更新与试读三件套变更分开判断。只用复核后的三件套，不跨入私有录音或独测集。若视频工作区出现，按 voice-timeline-export 交接。
- 审批按原提案摘要比对。R002.json 保留申请时的 pending 字段，实际授权读 state/R002.approval.json 和 D015。已有 runs/casting/R002 时本次额度已用，先查 private/batch.json 与 experiments/2026-12-23/r002/evidence.json。中断也不清目录或重新执行。仅存在下载账本时先查本区进程与未完分段，防止重复计费。
- 本机和科研工作共享。先核探测结果、实时可用内存、交换区和压力，再考虑大模型。参照 D016 及 experiments/2026-12-23/r002/PREFLIGHT.md 给本区进程限额。余量不足转做轻量检查，保护其他进程。默认离线恢复不加载推理模型。
- 证明材料为具体目录或文件的 SHA256、版本、命令和实测结果。每批分开保存拒收证据，维护 REVIEW_QUEUE 只供必要人类决策，工程问题由 Agent 自行推进。
