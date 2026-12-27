# 实验记录

每次真实实验用唯一 run_id 建目录，记录 run.json、环境、执行命令、输入/输出 hash、参考及 checkpoint/codec revision、精度、seed、后端、采样参数、成本、RTF、峰值显存、失败样本、QA、证据分类、结论和下一步。大音频与 checkpoint 走 runs/ 或授权外部存储，禁止 Git 跟踪。

最低记录字段：task / timestamp / git_revision / model_revision / codec_revision / backend / env / device / ref_sha256 / dataset_revision / script_sha256 / params / seed / produced_seconds / wall_seconds / gpu_count / billed_gpu_hours / peak_vram_bytes / cost_currency / cost / failure_count / result_paths / claim_status / limitations。

没有真实输出则 status=planned 或 blocked，不填假指标。
