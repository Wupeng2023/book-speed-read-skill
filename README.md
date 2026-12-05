<div align="center">

# 📖 book-speed-read · 书籍/长文速读 Skill

**任意文本 / 文件 / 链接 / 书名 → AI 拆解成带人物关系图、时间轴、思维导图的可视化速读报告**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.1.1-blue.svg)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.8%2B-green.svg)](#环境要求)
[![Status](https://img.shields.io/badge/status-public%20release-success.svg)](#)

作者：**wupeng** ｜ 版本：`1.1.1` ｜ 许可证：MIT

</div>

---

## 这是什么

把任意一篇文字或一本书，在不读完原文的前提下，拆解成零基础读者能快速读懂的结构化报告，并配上**人物关系图、时间轴/兴衰曲线、可折叠思维导图**三类可视化，全部渲染进一个零依赖、可直接双击打开的单文件 HTML。

支持四种体裁：小说 / 非虚构思想类 / 商业报告 / 历史文献。只给一个书名也能凭通识秒级直出（冷门书自动标注"基于通识，建议核对"）。几十万字的整本书也不会卡住——超过阈值会自动分块提取事实再汇总（见「长文本与大文件」）。

## ✨ 特性

- **四种输入来源**：粘贴文本、本地文件（`.txt/.md/.pdf/.epub/.docx`）、网页链接、或只给书名。
- **四体裁模板**：`fiction` 小说、`nonfiction` 非虚构、`business` 商业、`history` 历史，各有专属模块。
- **三种模型接入**：
  - **方式 A**：宿主 Agent 直接产出 JSON，`--json` 渲染；
  - **方式 B**：内置 OpenAI 兼容客户端，`--base-url / --api-key / --model`，可接 DeepSeek / 通义 / 智谱 / OpenAI / Moonshot 等；
  - **方式 C**：`--model-cmd` 外接任意命令封装私有网关。
- **来源可辨识**：JSON 顶层 `source: general|text` 区分书名通识直出与原文分析；通识版报告带醒目 badge、来源说明和免责页脚，不会被误认为原文拆解。
- **长文本自动分块**：超过 `--max-chars`（默认 6000 字）走 map-reduce，先逐块提事实再汇总去重；事实清单超限时分批无损预合并，不截断引文与数据点；没有模型后端时把分块落盘，交给宿主 Agent 逐块分析。
- **渲染前字段校验**：按模板比对顶层与嵌套字段名，缺字段、拼错字段（如 `charcter`、`realations`）会给出 `[校验]` 提示，`--strict` 可卡死不放行。
- **空文本兜底**：解析后有效文字少于 30 字直接报错并提示 OCR，避免扫描版 PDF 生成凭空报告。
- **书名通识直出**：`--title "<书名>" --genre <体裁>`，无需抓全文，秒级出报告。
- **零外链可视化**：内置 emoji 图标卡片、可拖拽缩放关系图、可折叠思维导图，单文件 HTML 离线可开。
- **纯标准库渲染**：`render_html.py` 不依赖任何第三方包；解析文件/抓网页才按需装可选库。

## 📂 目录结构

```
book-speed-read/
├── SKILL.md                  # Skill 主指令（触发条件、四体裁分流、长文本策略、质量红线）
├── README.md
├── LICENSE
├── CHANGELOG.md
├── templates/                # 四体裁输出 schema + Prompt
│   ├── fiction.json          # 小说/故事
│   ├── nonfiction.json       # 思想类/非虚构
│   ├── business.json         # 商业报告/文章
│   └── history.json          # 历史文献/史料
├── scripts/
│   ├── extract.py            # 文件/链接 → 纯文本与章节切块
│   ├── analyze.py            # 串联入口（取文本→模型→校验→渲染）
│   └── render_html.py        # 模型 JSON → 单文件可视化 HTML
├── references/style.md       # 零基础叙事口吻与避坑细则
├── icon.png                  # Skill 图标
└── examples/                 # 已跑通的示例输出，作为格式参照
    ├── honglou.json          # 《红楼梦》（小说）
    ├── littleprince.json     # 《小王子》（小说）
    ├── sapiens.json          # 《人类简史》（非虚构）
    ├── robotvac.json         # 扫地机器人选购简报（商业）
    └── qinshihuang.json      # 《史记·秦始皇本纪》（历史）
```

> `--demo` 同时兼容 `assets/examples/` 与根目录 `examples/` 两种布局。

## 🚀 快速开始

### 环境要求

- Python 3.8+。渲染与方式 A 仅用标准库；解析文件/抓网页按需安装可选依赖。
- Windows 下用 `python`，Linux / macOS 下用 `python3`，下文示例默认写 `python3`，Windows 请自行替换。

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

# 3) 渲染（带上体裁会同时做字段校验）
python3 scripts/analyze.py --json result.json --genre fiction -o report.html

# 只给书名（最快，凭通识直出，不抓全文）
python3 scripts/analyze.py --title "活着" --genre fiction -o report.html
```

> 位置参数直接给 `.json` 也可以，脚本会识别为结果文件直接渲染，例如 `python3 scripts/analyze.py result.json -o report.html`。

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

`--base-url` 可带或不带 `/v1`，脚本自动补全 `/chat/completions`。仅依赖 Python 标准库，无需安装 `openai` 包。接口不支持 `response_format`（HTTP 400/422）时自动去掉该参数重试一次；模型输出带代码块、前后缀会被容错解析，输出被截断则会明确报错，不会静默产出半份报告。

### 方式 C：外接模型命令（高级自定义）

`--model-cmd` 接收 stdin=文本、stdout=JSON 的任意命令，可自行封装私有 SDK 或网关：

```bash
python3 scripts/analyze.py book.pdf --genre fiction --model-cmd "./call_llm.sh" -o report.html
```

Windows 下路径含空格时用一对双引号包住，例如：

```powershell
python scripts\analyze.py book.pdf --genre fiction --model-cmd 'python "C:\my tools\call_llm.py"' -o report.html
```

### 预览内置示例

仓库内置了 5 份已跑通的示例数据（JSON），无需联网、无需 API Key，本地一条命令即可渲染出完整可视化报告（人物关系图、时间轴、思维导图、配图廊），双击生成的 HTML 即可查看：

```bash
# 小说
python3 scripts/analyze.py --demo honglou -o honglou.html
python3 scripts/analyze.py --demo littleprince -o littleprince.html
# 非虚构 / 商业 / 历史
python3 scripts/analyze.py --demo sapiens -o sapiens.html
python3 scripts/analyze.py --demo robotvac -o robotvac.html
python3 scripts/analyze.py --demo qinshihuang -o qinshihuang.html
```

> 推荐先跑 `--demo honglou`（《红楼梦》）：人物多、关系复杂，最能看出关系图的标签、同心圈与高度自适应效果。

## 🧩 长文本与大文件

整本书、几十万字的稿子不用手动切，按下面的规则交给脚本：

| 场景 | 处理方式 |
|---|---|
| 文本 ≤ `--max-chars`（默认 6000 字） | 一次性分析，和以前一样 |
| 文本超阈值 + 有模型后端（B/C） | 自动 map-reduce：逐块提取情节/人物/时间线/主题/金句/数据点；事实清单超过 24000 字符时分批无损预合并，再汇总去重成一份完整报告，进度打到 stderr |
| 文本超阈值 + 方式 A（无后端） | 分块写到 `--chunks-dir`（默认 `./chunks-<书名>`），Agent 逐块读、按模板合并成 `result.json`，再 `--json` 渲染 |
| 不想分块 | 加 `--no-chunk`，整段直接送模型（注意上下文上限） |
| 单块仍过大 / 输出被截断 | 调大 `--max-tokens`，或调小 `--max-chars` |

```bash
# 长文本，指定分块长度与分块目录
python3 scripts/analyze.py book.txt --genre fiction --max-chars 8000 --chunks-dir ./chunks-book -o report.html

# 渲染卡死质量：缺字段直接失败
python3 scripts/analyze.py --json result.json --genre history --strict -o report.html
```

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

- **人物关系图（小说）**：独立成卡、紧跟人物卡片，编号随模块自动连续。画布横向铺满整张卡片；纵向高度按人物层数给（每多一层约 +96px，上限 560px），人少的书不会拖成一张大方图。核心居中，每层半径按人数自动算；同层按与上层连线的方向排序，减少交叉；图内只放大坐标、不放大圆圈，人少是拉开间距而不是把圈撑大。淡淡的虚线同心圈表示"核心—至亲—外围"；连线走弓形、收在圆周外，线上用白底小标签直接标关系（优先"母子/夫妻/姨甥女"这类短称谓，与核心相连的边标签外移，标不下就省略而不是叠字）；爱情红虚线、婚姻蓝实线、亲属/主仆/庇护灰线，附图例；孤立节点自动落底排，不越界不重叠；支持拖拽平移、滚轮/按钮缩放。
- **兴衰曲线 / 时间轴**：小说按段落标 0–100 繁华/张力程度，短条标签放在条外并带备注；历史按年份排节点。
- **可折叠思维导图**：默认全部展开，一级分支点击展开/收起，支持二级 children 嵌套。
- **配图廊**：按体裁显示相关配图（小说经典场景、历史文物/场景、非虚构封面等），加载失败自动占位不崩。
- **商业模块**：一句话结论、适合谁、关键数据（带来源）、高/中/低优先级建议卡片（彩色徽章）、风险与应对表。
- **历史模块**：作者与成书、关键事件史料依据表（✔有据 / ⚠存疑 可信度标记）、史料价值与争议。
- **通用**：全书概览 KPI 指标卡 + 标签、30 秒速读、内容介绍，模块大标题统一圈码 ①②③… 连续编号，缺字段自动隐藏不占位；≤680px 窄屏有专门媒体查询，手机上不横向溢出。

## 🚧 质量红线

有原文时只依据原文、不臆造；书名直出允许通识但需标注"基于通识，建议核对"并置 `source: "general"`，不得与原文分析混为一谈；人物别名合并；时间线按章节/年份顺序；年份存疑标"约/存疑"；区分事实与观点；结局信息标【剧透】；面向零基础读者。详见 `references/style.md`。

## 🆕 1.1.1 更新了什么

| 方向 | 变化 |
|---|---|
| 来源标识 | JSON 顶层新增 `source: general\|text`；通识版报告头部有醒目 badge + 来源说明框 + 对应免责页脚，原文模式文案不变；书名直出时 Agent 必须口头说明未读取原文 |
| 校验 | 可选字段改为显式列表，`rise_fall` 不再被嵌套的"可选颜色"误判；递归检查嵌套拼错键（如 `realations`），不再静默丢字段 |
| 长文本 | 删除 reduce 阶段的 60 字硬截断；超限事实清单先分批无损预合并，再汇总，引文与数据点完整保留 |
| 容错 | 解析后有效文字少于 30 字直接报错并提示 OCR，不再对扫描版 PDF 生成凭空报告 |
| 文档 | README 目录结构与实际仓库对齐（`icon.png` 与 `examples/` 在根目录） |

完整记录见 [CHANGELOG.md](CHANGELOG.md)。

## 🆕 1.1.0 更新了什么

| 方向 | 变化 |
|---|---|
| 长文本 | 新增 `--max-chars / --no-chunk / --chunks-dir / --max-tokens`，超长文本走 map-reduce 分块 |
| 质量 | 渲染前按模板校验字段，`--strict` 可直接阻断；拼错字段不再静默丢字段 |
| 关系图 | 重做布局：满卡宽、按层数定高、弓形连线、关系标签、同心圈、字号自适应，修复婚姻线黑楔形与第七点起溢出全屏 |
| 兼容 | `--demo` 覆盖五个体裁并支持多路径定位；方式 B 兼容不支持 `response_format` 的接口；模型输出容错解析 |
| 工程 | frontmatter 收敛通过 Skill 规范校验；目录精简为 `SKILL.md + templates + scripts + references + assets`，示例统一 JSON |

完整记录见 [CHANGELOG.md](CHANGELOG.md)。

## 📄 许可证

本项目基于 [MIT License](LICENSE) 开源，© 2026 wupeng。

## ⚠️ 免责声明

- 本工具仅用于内容梳理与快速理解，不构成法律、医疗、投资等专业结论。
- 书名通识直出模式基于模型已有知识，可能存在误差或过时，关键事实请以原书/权威来源核对。
- 生成的配图链接、引文、人物关系以模型产出为准，使用者需自行校验版权与准确性。
