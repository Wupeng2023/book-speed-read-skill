<div align="center">

# 📖 book-speed-read · 书籍/长文速读 Skill

**任意文本 / 文件 / 链接 / 书名 → AI 拆解成带人物关系图、时间轴、思维导图的可视化速读报告**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.8%2B-green.svg)](#环境要求)
[![Status](https://img.shields.io/badge/status-public%20release-success.svg)](#)

作者：**wupeng** ｜ 版本：`1.0.0` ｜ 许可证：MIT

</div>

---

## 这是什么

把任意一篇文字或一本书，在不读完原文的前提下，拆解成零基础读者能快速读懂的结构化报告，并配上**人物关系图、时间轴/兴衰曲线、可折叠思维导图**三类可视化，全部渲染进一个零依赖、可直接双击打开的单文件 HTML。

支持四种体裁：小说 / 非虚构思想类 / 商业报告 / 历史文献。只给一个书名也能凭通识秒级直出（冷门书自动标注"基于通识，建议核对"）。

## ✨ 特性

- **四种输入来源**：粘贴文本、本地文件（`.txt/.md/.pdf/.epub/.docx`）、网页链接、或只给书名。
- **四体裁模板**：`fiction` 小说、`nonfiction` 非虚构、`business` 商业、`history` 历史，各有专属模块。
- **三种模型接入**：
  - **方式 A**：宿主 Agent 直接产出 JSON，`--json` 渲染；
  - **方式 B**：内置 OpenAI 兼容客户端，`--base-url / --api-key / --model`，可接 DeepSeek / 通义 / 智谱 / OpenAI / Moonshot 等；
  - **方式 C**：`--model-cmd` 外接任意命令封装私有网关。
- **书名通识直出**：`--title "<书名>" --genre <体裁>`，无需抓全文，秒级出报告。
- **零外链可视化**：内置 emoji 图标卡片、可拖拽缩放关系图、可折叠思维导图，单文件 HTML 离线可开。
- **纯标准库渲染**：`render_html.py` 不依赖任何第三方包；解析文件/抓网页才按需装可选库。

## 📂 目录结构

```
book-speed-read/
├── SKILL.md                  # Skill 主指令（触发条件、四体裁分流、质量红线）
├── README.md
├── LICENSE
├── CHANGELOG.md
├── templates/                # 四体裁输出 schema + Prompt
│   ├── fiction.json          # 小说/故事
│   ├── nonfiction.json       # 思想类/非虚构
│   ├── business.json         # 商业报告/文章
│   └── history.json         # 历史文献/史料
├── scripts/
│   ├── extract.py           # 文件/链接 → 纯文本与章节切块
│   ├── analyze.py            # 串联入口（取文本→模型→渲染）
│   └── render_html.py        # 模型 JSON → 单文件可视化 HTML
├── references/style.md       # 零基础叙事口吻与避坑细则
└── examples/                 # 已跑通的示例输出，作为格式参照
    ├── honglou_result.py     # 《红楼梦》（小说）
    ├── littleprince.json     # 《小王子》（小说）
    ├── sapiens.json          # 《人类简史》（非虚构）
    ├── robotvac.json         # 扫地机器人选购简报（商业）
    └── qinshihuang.json      # 《史记·秦始皇本纪》（历史）
```

## 🚀 快速开始

### 环境要求

- Python 3.8+。渲染与方式 A 仅用标准库；解析文件/抓网页按需安装可选依赖。

```bash
# 克隆仓库
git clone https://github.com/Wupeng2023/book-speed-read-skill.git
cd book-speed-read-skill
```

### 方式 A：宿主 Agent 直接产出（默认）

Agent 自己读切好的文本，按对应模板的 `system_prompt` + `schema` 生成 `result.json`，再渲染：

```bash
# 1) 取文本（文件或链接）
python3 scripts/extract.py book.pdf
python3 scripts/extract.py --url https://example.com/article

# 2) Agent 按 templates/<体裁>.json 产出 result.json

# 3) 渲染
python3 scripts/analyze.py --json result.json -o report.html

# 只给书名（最快，凭通识直出，不抓全文）
python3 scripts/analyze.py --title "活着" --genre fiction -o report.html
```

### 方式 B：内置 OpenAI 兼容客户端（自接 API，推荐）

无需自己写脚本，`--base-url / --api-key / --model` 直连任意 OpenAI 兼容接口。密钥优先读环境变量，不要写进脚本：

```bash
# 直接传参
python3 scripts/analyze.py book.pdf --genre fiction \
    --base-url https://api.deepseek.com --model deepseek-chat \
    --api-key $DEEPSEEK_API_KEY -o report.html

# 或用环境变量（推荐，避免密钥出现在命令历史）
export BOOK_BASE_URL=https://api.deepseek.com
export BOOK_API_KEY=sk-xxxx
export BOOK_MODEL=deepseek-chat
python3 scripts/analyze.py book.pdf --genre fiction -o report.html
```

`--base-url` 可带或不带 `/v1`，脚本自动补全 `/chat/completions`。仅依赖 Python 标准库，无需安装 `openai` 包。

### 方式 C：外接模型命令（高级自定义）

`--model-cmd` 接收 stdin=文本、stdout=JSON 的任意命令，可自行封装私有 SDK 或网关：

```bash
python3 scripts/analyze.py book.pdf --genre fiction --model-cmd "./call_llm.sh" -o report.html
```

### 预览内置示例

仓库内置了 5 份已跑通的示例数据，无需联网、无需 API Key，本地一条命令即可渲染出完整可视化报告（人物关系图、时间轴、思维导图、配图廊），双击生成的 HTML 即可查看：

```bash
# 小说
python3 scripts/analyze.py --demo honglou -o honglou.html
python3 scripts/analyze.py --demo littleprince -o littleprince.html
# 非虚构 / 商业 / 历史
python3 scripts/analyze.py --demo sapiens -o sapiens.html
python3 scripts/analyze.py --demo robotvac -o robotvac.html
python3 scripts/analyze.py --demo qinshihuang -o qinshihuang.html
```

> 推荐先跑 `--demo honglou`（《红楼梦》）：内置完整小说样例，能看到人物关系图、兴衰曲线、可折叠思维导图与经典场景配图的全部效果。

## 📦 支持格式与可选依赖

| 输入 | 是否内置 | 需要安装 |
|---|---|---|
| `.txt` / `.md` | ✅ | 无 |
| `.pdf` | 可选 | `pip install pypdf` |
| `.epub` | 可选 | `pip install ebooklib beautifulsoup4` |
| `.docx` | 可选 | `pip install python-docx` |
| 网页 `--url` | 可选 | `pip install requests beautifulsoup4` |

反爬/失效链接会提示改用粘贴文本，不会崩溃。

## 🎨 可视化能力

- **人物关系图（小说）**：核心人物居中，BFS 自动分层；爱情红虚线、婚姻蓝实线、亲属/主仆/庇护灰线，附图例；孤立节点自动落底排，不越界不重叠；支持拖拽平移、滚轮/按钮缩放。
- **兴衰曲线 / 时间轴**：小说按段落标 0–100 繁华/张力程度；历史按年份排节点。
- **可折叠思维导图**：默认全部展开，一级分支点击展开/收起，支持二级 children 嵌套。
- **配图廊**：按体裁显示相关配图（小说经典场景、历史文物/场景、非虚构封面等），加载失败自动占位不崩。
- **商业模块**：一句话结论、适合谁、关键数据（带来源）、高/中/低优先级建议卡片（彩色徽章）、风险与应对表。
- **历史模块**：作者与成书、关键事件史料依据表（✔有据 / ⚠存疑 可信度标记）、史料价值与争议。
- **通用**：全书概览 KPI 指标卡 + 标签、30 秒速读、内容介绍，模块大标题统一圈码 ①②③… 连续编号，缺字段自动隐藏不占位。

## 🚧 质量红线

有原文时只依据原文、不臆造；书名直出允许通识但需标注"基于通识，建议核对"；人物别名合并；时间线按章节/年份顺序；年份存疑标"约/存疑"；区分事实与观点；结局信息标【剧透】；面向零基础读者。详见 `references/style.md`。

## 📄 许可证

本项目基于 [MIT License](LICENSE) 开源，© 2026 wupeng。

## ⚠️ 免责声明

- 本工具仅用于内容梳理与快速理解，不构成法律、医疗、投资等专业结论。
- 书名通识直出模式基于模型已有知识，可能存在误差或过时，关键事实请以原书/权威来源核对。
- 生成的配图链接、引文、人物关系以模型产出为准，使用者需自行校验版权与准确性。
