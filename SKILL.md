---
# ── 豆包 / Doubao（本地安装）字段 ──
name: book-speed-read
version: 1.0.0
author: wupeng
icon: assets/icon.png
description: 任意输入一篇文字、一本书，或直接只给一个书名（粘贴文本、上传 PDF/EPUB/TXT/DOCX/MD 文件、网页链接、或仅输入书名），由 AI 分析后输出故事大纲、人物及其关系图、年份/情节时间线、主旨思想、内容介绍、金句，并渲染成含人物关系图、兴衰/时间轴图、全书结构思维导图、模块与人物内置图标卡片的速读报告，让零基础读者用很短时间读懂一本书或一篇长文。只给书名时无需抓全文，模型凭通识秒级直出报告（冷门书标注“基于通识，建议核对”）。当用户要求"速读""快速读懂""拆解这本书/这篇文章""做读书笔记""人物关系梳理""时间线梳理""全书思维导图""这本书讲了什么"时使用。

# ── SkillHub（skillhub.cn / 腾讯）CLI 发布字段 ──
slug: book-speed-read-wupeng
displayName: 书籍速读 Book Speed Read
summary: 任意文本/文件/链接/书名 → AI 拆解成带人物关系图、时间轴、思维导图的可视化速读报告；支持小说/非虚构/商业/历史四体裁，可自接任意 OpenAI 兼容 API，只给书名也能秒级直出。
license: MIT

# ── 龙蜥 SkillHub（ZIP / Gitee）字段 ──
org_name: ""
contributor_type: personal
---

# Book Speed Read（书籍/长文速读）

把任意一篇文字或一本书，在不读完原文的前提下，拆解成零基础读者能快速读懂的结构化报告，并配上人物关系图、时间轴、思维导图三类可视化。

## 适用与不适用

- **适用**：小说/故事、思想类/非虚构、商业报告/文章、历史文献/史料；支持粘贴文本、本地文件（PDF/EPUB/TXT/DOCX/MD）、网页链接。
- **不适用**：纯代码、无文本内容的图片、需要专业法律/医疗定论的材料（本 Skill 只做内容梳理，不提供专业结论）。

## 工作流程

1. **获取文本**：先判断输入来源。
   - **只给书名/文章名（最快路径，优先走这条）**：用户只输入书名、没贴文本也没给文件链接时，**不要先联网找全文**，直接进入第 2、3 步，模型凭已有通识按模板产出 JSON，秒级出报告；冷门/小众或自己不确定的书，在字段末尾标注"（基于通识，建议核对）"，不编造回目、数字、原文引文。
   - 粘贴文本：直接使用。
   - 本地文件：运行 `scripts/extract.py` 解析（支持 PDF/EPUB/TXT/DOCX/MD），输出纯文本与章节切分。
   - 网页链接：用 `scripts/extract.py --url <url>` 抓取正文；抓不到正文时，提示用户粘贴文本。
   - 文本很长（长篇小说/厚书）：按章节或固定字数切块，分块分析后合并，避免一次性超出上下文。
2. **判定体裁**：按 `templates/` 下四套模板之一分流；用户已指定体裁则遵从，否则按内容自动判断：
   - `fiction` 虚构/小说 → `templates/fiction.json`
   - `nonfiction` 非虚构/思想类 → `templates/nonfiction.json`
   - `business` 商业报告/文章 → `templates/business.json`
   - `history` 历史文献/史料 → `templates/history.json`
3. **按模板让模型输出 JSON**：把切块文本（或书名直出模式下只给书名）连同对应模板的 Prompt 交给模型，严格按模板 schema 返回 JSON。书名直出时用 `--title "<书名>" --genre <体裁>` 让脚本自动拼通识模式 Prompt。
4. **渲染报告**：用 `scripts/analyze.py` 串联（取文本→模型→渲染），或直接把模型 JSON 喂给 `scripts/render_html.py` 渲染成单文件 HTML（概览 KPI、内容介绍、大纲、人物卡+关系图、时间线+兴衰曲线、可折叠思维导图、金句、30 秒速读）。
5. **交付**：把生成的 HTML 交给用户；同时在对话里给出 30 秒速读版和一句话故事。

### 模型接入（三种方式，任选；本 Skill 不内置任何厂商密钥）
- **方式 A｜宿主 Agent 直接产出（默认）**：Agent 自己读切好的文本，按对应模板的 `system_prompt` + `schema` 生成 `result.json`，再执行：
  `python3 scripts/analyze.py --json result.json -o report.html`
- **方式 B｜内置 OpenAI 兼容客户端（他人自接 API）**：用 `--base-url / --api-key / --model` 直连任意 OpenAI 兼容接口（DeepSeek、通义、智谱、OpenAI、Moonshot 等），密钥优先读环境变量，不要写进脚本：
  ```bash
  python3 scripts/analyze.py book.pdf --genre fiction \
      --base-url https://api.deepseek.com --model deepseek-chat \
      --api-key $DEEPSEEK_API_KEY -o report.html
  ```
  环境变量替代：`BOOK_BASE_URL` / `BOOK_API_KEY` / `BOOK_MODEL`。`--base-url` 可带或不带 `/v1`，脚本自动补全 `/chat/completions`。
- **方式 C｜外接命令（高级自定义）**：用 `--model-cmd` 指定一个 stdin 收文本、stdout 出 JSON 的命令，可自行封装任意 SDK 或私有网关：
  `python3 scripts/analyze.py book.pdf --genre fiction --model-cmd "./call_llm.sh" -o report.html`
- 单独取文本：`python3 scripts/extract.py book.pdf` 或 `--url <url>`；单独渲染：`python3 scripts/render_html.py --json result.json -o report.html`；内置示例：`--demo honglou|littleprince|sapiens|robotvac|qinshihuang`（分别对应小说/小说/非虚构/商业/历史）。

## 质量红线（必须遵守）

- **只依据原文，不臆造**：有原文时，人物、事件、年份、数字、引文都必须能在原文找到依据；找不到就留空或标注"原文未提及"，禁止编造。
- **书名直出例外**：仅给书名、无原文时，允许凭通识产出；对不确定的细节和冷门作品标注"（基于通识，建议核对）"，不要硬编具体回目、数字或原文引文。
- **人物别名合并**：同一人物的不同称呼（字、号、绰号、称谓）合并为一条，relations 里写清关系类型。
- **时间线按章节/时间顺序**，不打乱；年份不确定时标"约"或"存疑"。
- **区分事实与观点**：非虚构/历史类要分清作者观点、原文事实、后世转述。
- **面向零基础读者**：默认读者没读过，叙事口吻通俗，专有名词第一次出现时简短解释。
- **标注剧透**：结局类信息在报告中明确提示"含结局剧透"。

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

- **内置图标（零外链、永不失效）**：每个大模块标题前配固定 emoji，人物卡带头像 emoji，大纲阶段、时间节点、观点/建议/风险、金句都配小图标；长段介绍按句号拆成短要点列表，避免大段密文。配图廊仅在模型能拿到可用图片 URL 时填充，没有就留空，不影响其余模块。
- **人物关系图**：核心人物居中，亲属/情感/婚姻关系用不同线型区分（真爱虚线、婚姻实线、亲属灰线），附图例；节点多时分层布局，支持拖拽平移与滚轮/按钮缩放，避免连线交叉、圆圈重叠。
- **时间轴/兴衰曲线**：小说类用"繁华/紧张程度"横向条形表现由盛转衰或情节张力；历史类按年份排列事件节点。
- **思维导图**：中心书名向外放射主线、暗线/结构、人物群、主题、关键场景/概念等分支；已实现为可折叠可点击交互树（一级分支点击展开/收起，支持二级 children 嵌套，**默认全部展开**，点击分支标题即可折叠）。

## 文件说明

- `templates/*.json`：四体裁的输出 schema 与对应 Prompt，分析时直接取用。
- `scripts/extract.py`：文件/链接 → 纯文本与章节切块。
- `scripts/analyze.py`：串联入口（取文本→模型→渲染），支持 `--json`（方式A）、`--title "<书名>"`（书名通识直出，不抓全文）、`--base-url/--api-key/--model`（方式B 内置 OpenAI 兼容）、`--model-cmd`（方式C）、`--demo`。
- `scripts/render_html.py`：模型 JSON → 单文件可视化 HTML（内置 emoji 图标卡片、关系图自动分层可拖拽缩放、可折叠思维导图）。
- `references/style.md`：零基础叙事口吻与避坑细则。
- `examples/`：已跑通的示例输出（如《红楼梦》），作为格式参照。

## 快速开始

用户给一段文本或一本书后：只给书名时直接走通识直出（`--title "<书名>" --genre <体裁>`，无需抓全文，秒级）；有文本/文件/链接时走方式 A：`extract.py 取文本 → 判定体裁 → Agent 套模板出 result.json → analyze.py --json 渲染 → 交付 HTML + 对话内 30 秒速读`。需要接外部模型时用方式 B（`--base-url/--api-key/--model`）或方式 C（`--model-cmd`）。

## 作者

wupeng
