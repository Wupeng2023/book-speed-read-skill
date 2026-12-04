# Changelog

本项目版本号遵循 `MAJOR.MINOR.PATCH`：
- MAJOR：架构重构、不兼容变更
- MINOR：新增功能 / 体裁 / 模板
- PATCH：修 Bug、改文案、微调边界

## [1.0.0] - 2026-12-04

首个公开版本。

### 新增
- 四体裁输出模板：`fiction`（小说）、`nonfiction`（非虚构/思想）、`business`（商业报告）、`history`（历史文献）。
- 三种模型接入方式：
  - 方式 A：宿主 Agent 直接产出 JSON，`--json` 渲染；
  - 方式 B：内置 OpenAI 兼容客户端，`--base-url / --api-key / --model`，支持环境变量 `BOOK_BASE_URL / BOOK_API_KEY / BOOK_MODEL`；
  - 方式 C：`--model-cmd` 外接任意命令封装私有网关。
- 书名通识直出：`--title "<书名>" --genre <体裁>`，无需抓全文，秒级出报告，冷门书标注"基于通识，建议核对"。
- 文本获取：`extract.py` 支持 `.txt/.md/.pdf/.epub/.docx` 与 `--url` 网页正文抓取，按章节/固定字数切块。
- 单文件可视化 HTML：内置 emoji 图标卡片、可拖拽缩放人物关系图、可折叠思维导图、兴衰曲线/时间轴、30 秒速读。
- 五份内置 `--demo`：红楼梦、小王子、人类简史、扫地机器人、秦始皇本纪。

### 质量红线
- 有原文时只依据原文、不臆造；书名直出允许通识但需标注；人物别名合并；时间线按序；区分事实与观点；标注剧透。
