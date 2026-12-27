# 测试 fixture

episode.fixture.json 为虚构结构化台本；render_manifest.fixture.json 为手工构造的契约测试数据，其时长是占位数值，不是语音实测。没有 WAV，没有实际配音和对齐，不得用于发布、试听或训练。运行 scripts/validate_contracts.py 检验结构、部分跨字段约束及负例。P1 现可用 .venv/bin/python scripts/run_mock.py 生成新开发清单。生产文件完整性检查已实现，正式审批和许可查账尚未接入。
