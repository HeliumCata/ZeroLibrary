---
name: voice-synthesis
description: Render, retry, cache and version turn-level speech using approved models and references; run local or approved cloud backends.
---

# voice-synthesis

输入通过 ingest 的台本及 director plan。检查资源、许可、角色 canonical、backend revision、预算和审批；运行 healthcheck。同 GPU 默认单重任务，按模型分组，限候选与重试。cache key 含所有影响输出的条件和版本；输出临时文件、验证后原子 rename。每个 candidate 唯一 run_id，记录 WAV/hash、参数、耗时、设备与失败。生产禁止 mock。

OOM/timeout/重复生成循环/解码错误分类处置，有限重试后停。云 API 必须有外发和付费批准，不把密钥写到日志。对单轮重制，保留旧批准资产，只更新该轮和时间轴依赖。QA 未批准不导出 approved。输出真实 run manifest、候选文件、预算统计、失败清单；不承诺音色一致直到 QA。

## 本地运行与恢复

1. P1 用 .venv/bin/python scripts/run_mock.py，指定 --corpus v2-re 时走已核对 C021 的兼容层。检查 run.json 的 hits/misses、plan 的 mapping、controls 和 manifest 的 fixture/draft。切勿把开发时长送到视频生产。
2. P2 技术回归按 experiments/2026-12-23/RESULTS.md。先 verify-only 两组资产，查上次失败和 max_retries_per_turn。仅在需要新实测时用 timeout 600 .venv-nano/bin/python scripts/nano_smoke.py --case original --seed 1224。仅支持白名单无参考句，不绑定人物。用返回的唯一 run_id 调用 timeout 600 .venv-asr/bin/python scripts/check_smoke_asr.py，核验哈希后将关联 ASR 作为追加证据，保留原 run.json。新的批次复用 scripts/verify_runs.py 中 summary 生成独立小型证据索引，绝不改历史批次以消除失败。
3. 当前 T004 与 T037 已达该配置的重试上限。遇量程越界立即保留诊断，禁止直接截幅后放行。若另开增益研究须有独立版本、对照和预算，不能算原批次成功。

## 共享主机和一次性选角

R002 的资源保护在 scripts/r002_batch.py 及 D016。单一监督进程依次运行 .venv-vg 与 .venv-asr，禁止两个重模型同驻。未获新批次授权时仅做离线检查。已存在批次目录时按原状态恢复，STOPPED、STARTED 或缺收据都先核实错误与进程，不重复消费。后续任务的 CPU、内存和时限根据实时探测与授权单独确定。不要为语音任务改变其他进程、驱动或系统设置。
