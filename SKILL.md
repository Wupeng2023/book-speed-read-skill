---
name: book-speed-read
agent_created: true
description: 任意输入一篇文字、一本书，或直接只给一个书名（粘贴文本、上传 PDF/EPUB/TXT/DOCX/MD、网页链接、或仅输入书名），产出故事大纲、人物及关系图、年份/情节点时间线、主旨、内容介绍、金句，并渲染成含人物关系图、兴衰/时间轴、可折叠思维导图、图标卡片的单文件 HTML 速读报告，让零基础读者快速读懂一本书或长文。只给书名时无需抓全文，凭通识秒级直出（冷门书标注"基于通识，建议核对"）。当用户要求"速读""快速读懂""拆解这本书/这篇文章""做读书笔记""人物关系梳理""时间线梳理""全书/全文思维导图""这本书讲了什么"时使用。
metadata:
  author: wupeng
  version: 1.1.1
  icon: icon.png
---

# Book Speed Read（书籍/长文速读）

把一篇文字或一本书拆成零基础读者能快速读懂的结构化报告，并配人物关系图、时间轴/兴衰曲线、思维导图三类可视化。

## 适用与不适用

- **适用**：小说/故事、思想类/非虚构、商业报告/文章、历史文献/史料；支持粘贴文本、本地文件（PDF/EPUB/TXT/DOCX/MD）、网页链接、只给书名。
- **不适用**：纯代码、无文本内容的图片、需要专业法律/医疗定论的材料（只做内容梳理，不给专业结论）。

## 工作流程

1. **获取文本**
   - **只给书名/文章名（最快路径，优先走这条）**：不要联网找全文，直接进第 2、3 步，凭通识按模板产出；冷门或自己不确定的书，在字段末尾标注"（基于通识，建议核对）"，不编造回目、数字、原文引文。
   - 粘贴文本：直接使用。
   - 本地文件：`scripts/extract.py` 解析，支持 PDF/EPUB/TXT/DOCX/MD。
   - 网页链接：`scripts/extract.py --url <url>`；抓不到正文就提示用户粘贴文本。
   - 长文本（超过 `--max-chars`，默认 6000 字）交给脚本自动分块，见下文「长文本」。
2. **判定体裁**（用户已指定则遵从）：`fiction` / `nonfiction` / `business` / `history`，分别对应 `templates/` 下同名 JSON。
3. **产出 JSON**：把文本（或只给书名时的书名）连同模板的 `system_prompt` + `schema` 交给模型，严格按 schema 返回 JSON；字段名逐字照抄模板，拼错会被渲染层静默丢弃。JSON 顶层必须写入 `source` 字段：只给书名、凭通识产出时填 `"general"`，依据原文产出时填 `"text"`；渲染层据此显示来源标识与对应免责文案。
4. **校验**：渲染前按模板检查字段（含嵌套字段，如 `relations` 拼错会报出），缺少/拼错打印 `[校验]` 提示；需要卡死质量时加 `--strict`。顶层可选字段仅 `extra_people_note`、`gallery`。
5. **渲染**：`scripts/analyze.py` 一条命令串完（取文本→模型→校验→渲染），产出单文件 HTML。
6. **交付**：HTML 发布成在线链接（环境有 html 发布能力时）或直接用 present_files 交给用户；同时给出 30 秒速读版和一句话故事。不要只回复文件路径。若本次为书名直出（`source="general"`），必须在回复中明确告知用户"这是基于通识生成的速读版，未读取原文，建议对照原书核对"，不得表述为对原文的拆解。

### 模型接入（三选一，本 Skill 不内置任何厂商密钥）

- **方式 A｜宿主 Agent 直接产出（默认）**：Agent 自己读文本，按模板生成 `result.json`，再 `--json result.json --genre <体裁>` 渲染。长文本时脚本会把分块文件写到 `--chunks-dir`，逐块分析后合并。
- **方式 B｜内置 OpenAI 兼容客户端**：`--base-url/--api-key/--model` 直连 DeepSeek、通义、智谱、OpenAI、Moonshot 等。密钥优先走环境变量 `BOOK_BASE_URL / BOOK_API_KEY / BOOK_MODEL`，不要写进脚本。接口不支持 `response_format` 时会自动去掉该参数重试一次。
- **方式 C｜外接命令**：`--model-cmd` 指定 stdin 收文本、stdout 出 JSON 的命令，可封装任意 SDK 或私有网关。

## 长文本（超过 --max-chars）

- **有模型后端（B/C）**：自动 map-reduce——逐块提取事实（情节/人物/时间线/主题/金句/数据点）；事实清单超过 24000 字符时先分批无损预合并（保留完整引文与数据点，不截断），再汇总去重成一份完整报告；每轮进度打到 stderr。
- **方式 A（无后端）**：把分块写入 `--chunks-dir`（默认 `./chunks-<书名>`），Agent 逐块读、按模板合并成 `result.json`，再 `--json` 渲染。**不要**把整本书一次性塞进 prompt。
- 单块过大或输出被截断时：调大 `--max-tokens`，或调小 `--max-chars`。

## 质量红线（必须遵守）

- **只依据原文，不臆造**：有原文时，人物、事件、年份、数字、引文都要能在原文找到；找不到就留空或标"原文未提及"。
- **书名直出例外**：仅给书名、无原文时允许凭通识产出，不确定处标"（基于通识，建议核对）"，不硬编回目、数字、原文引文；同时置 `source: "general"`，不能与原文分析混为一谈。
- **人物别名合并**：字、号、绰号、称谓合并为一条，relations 写清关系类型。
- **时间线按章节/时间顺序**，不打乱；年份不确定标"约"或"存疑"。
- **区分事实与观点**：非虚构/历史类分清作者观点、原文事实、后世转述。
- **面向零基础读者**：默认读者没读过，专有名词首次出现时简短解释。
- **标注剧透**：结局类信息明确提示"含结局剧透"。

## 输出模块对照（按体裁）

| 模块 | fiction | nonfiction | business | history |
|---|---|---|---|---|
| 一句话故事/结论 | logline | intro | core_conclusion | intro |
| 结构大纲 | outline（开端/发展/高潮/结局） | structure（章节脉络） | outline（章节要点） | events（事件+证据） |
| 人物 | characters + relations（关系图） | characters_or_authors | — | characters |
| 时间线 | timeline（按章节） | timeline（观点演变） | data_findings（含数字出处） | timeline（年份，存疑标注） |
| 主旨/主题 | themes | key_ideas（观点+原文依据） | recommendations / risks | historical_value |
| 金句 | quotes（带回目） | quotes（带出处） | — | — |
| 30 秒速读 | thirty_sec_summary | thirty_sec_summary | audience_fit | — |

## 可视化要求

- **内置图标（零外链、永不失效）**：模块标题前配 emoji，人物卡带头像，大纲阶段、时间节点、观点/建议/风险、金句都配小图标；长段介绍按句号拆成短要点。配图廊只在有可用图片 URL 时填充，没有留空不影响其他模块。
- **人物关系图**：独立成卡，紧跟人物卡片；画布横向铺满卡片，纵向高度按人物层数给（约每多一层 +96px，上限 560px），人少的书不会拖成一张大方图；图在画布内只放大坐标不放大圆圈，人少时间距拉开而不是把圈撑大；核心居中，每层半径按人数自动计算，同层按与上层连线的方向排序以减少交叉；淡淡的同心圈对应“核心—至亲—外围”层级；线上用白底小标签直接标出关系（优先用“母子/父子/夫妻/姨甥女”这类短称谓，与核心相连的边标签往外挪，标不下时省略而不是叠字）；真爱虚线、婚姻实线、亲属灰线并附图例；连线为弓形且收在圆周外，可拖拽缩放。
- **时间轴/兴衰曲线**：小说用"繁华/张力"横向条形表现由盛转衰；历史按年份排节点。
- **思维导图**：中心书名向外放射主线、暗线、人物群、主题、关键场景；一级分支可点击折叠，支持二级嵌套，默认全展开。

## 文件说明

- `templates/*.json`：四体裁 schema 与 Prompt。
- `scripts/extract.py`：文件/链接 → 纯文本与章节切块。
- `scripts/analyze.py`：串联入口（`--json` / `--title` / `--base-url` / `--model-cmd` / `--demo` / `--max-chars` / `--strict` / `--chunks-dir`）。
- `scripts/render_html.py`：模型 JSON → 单文件 HTML（图标卡片、可拖拽缩放关系图、可折叠思维导图）。
- `references/style.md`：零基础叙事口吻与避坑细则。
- `examples/*.json`：五个体裁已跑通的示例（honglou / littleprince / sapiens / robotvac / qinshihuang），用 `--demo` 直接看效果。

依赖（只装用到的，缺失时脚本会给出明确提示）：PDF 需 `pypdf`；EPUB 需 `ebooklib` + `beautifulsoup4`；DOCX 需 `python-docx`；网页抓取需 `requests` + `beautifulsoup4`；TXT/MD 与渲染无第三方依赖。

文本量兜底：文件/网页解析后若有效文字少于 30 字，脚本直接报错并提示先做 OCR 或改用粘贴文本，不会把空文本送进模型凭空生成报告（扫描版 PDF、纯图片 EPUB/DOCX 走这里）。

## 快速开始

Windows（PowerShell，用 `python`）：
```powershell
python scripts\analyze.py book.pdf --genre fiction -o report.html
python scripts\analyze.py long.txt --genre fiction --max-chars 6000 -o report.html
python scripts\analyze.py --json result.json --genre fiction --strict -o report.html
python scripts\analyze.py --title "活着" --genre fiction -o report.html
python scripts\analyze.py --demo honglou -o demo.html
$env:BOOK_BASE_URL="https://api.deepseek.com"; $env:BOOK_API_KEY="sk-xxx"; $env:BOOK_MODEL="deepseek-chat"
python scripts\analyze.py book.pdf --genre fiction --max-tokens 4096 -o report.html
```

Linux/macOS（用 `python3`）：
```bash
python3 scripts/analyze.py book.pdf --genre fiction -o report.html
BOOK_BASE_URL=https://api.deepseek.com BOOK_API_KEY=$DEEPSEEK_API_KEY BOOK_MODEL=deepseek-chat \
  python3 scripts/analyze.py book.pdf --genre fiction --max-tokens 4096 -o report.html
```

`--model-cmd` 在 Windows 下路径含空格时要用一对双引号包住，例如 `--model-cmd 'python "C:\my tools\call_llm.py"'`。

## 作者

wupeng
