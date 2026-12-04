# book-speed-read

![version](https://img.shields.io/badge/version-1.1.0-8b5e3c)
![license](https://img.shields.io/badge/license-MIT-2f7d5b)
![python](https://img.shields.io/badge/python-3.8%2B-3a4658)

把一个书搭成一份能直接发给同事的单文件 HTML 速读报告。

## 它做什么

- 输入：整本书的正文、PDF / EPUB / TXT / DOCX / MD、网页链接，甚至只给一个书名
- 输出：一份单文件 HTML（不依赖任何前端库、不调外网），含全书概览、30 秒速读、故事大纲、人物卡片、人物关系图、兴衰曲线与情节时间线、结构思维导图、金句摘录等模块
- 体裁：小说 / 非虚构 / 商业 / 历史 四套模板，模块按内容自动取舍，缺字段自动隐藏，不跳号

## 快速开始（零依赖）

```bash
git clone https://github.com/Wupeng2023/book-speed-read-skill.git
cd book-speed-read-skill
python scripts/render_html.py --demo honglou -o demo.html
```

打开 `demo.html` 即可看到《红楼梦》的完整效果（示例数据在 `examples/honglou.json`）。五个自带示例：

```bash
python scripts/render_html.py --demo littleprince -o demo.html   # 小王子
python scripts/render_html.py --demo sapiens     -o demo.html   # 人类简史
python scripts/render_html.py --demo robotvac     -o demo.html   # 扫地机器人（商业）
python scripts/render_html.py --demo qinshihuang -o demo.html   # 秦始皇（历史）
```

## 两步流水线

```bash
# 1. 抽取正文（只支持 pdf/epub/txt/docx 等本地文件时用；在线链接可由 Agent 直接读）
python scripts/extract.py book.epub -o book.txt

# 2. 模型按模板产出结果 JSON（这一步由 Agent 完成，或人工写好 result.json）

# 3. 渲染成单文件 HTML
python scripts/render_html.py result.json -o report.html
```

Windows 下把 `python` 换成 `py` 即可，脚本本身无平台差异。

## 目录结构

```
book-speed-read/
├── SKILL.md              # 技能说明与使用流程（Agent 读这个）
├── CHANGELOG.md
├── scripts/
│   ├── extract.py        # PDF/EPUB/DOCX/TXT 抽正文
│   ├── analyze.py        # 长文分块摘要、字段校验、结果合并
│   └── render_html.py    # JSON → 单文件 HTML（零依赖）
├── templates/            # fiction / nonfiction / business / history 四套结果模板
├── references/style.md   # 文案与排版约束
└── examples/             # 五个体裁的完整结果示例（JSON）
```

输出始终是一个自包含的 `.html`：样式和 JS 全部内联，拷给任何人双击就能看。

## 1.1.0 主要变化

- **长文本不再丢内容**：`analyze.py` 改为 map-reduce 分块阅读（按章节/字数切块，逐块抽取后合并），不再直接把整本书塞进一次上下文。
- **模型输出更可控**：对每个块做字段校验与补空，接口超时/限流时自动重试或降级，不因一块失败而整本重来。
- **跨平台命令**：`SKILL.md` 里同时给出 Windows（`py`）与 macOS / Linux（`python3`）的写法。
- **人物关系图重做**：按关系自动分层（BFS），同层按邻居方向排序减少连线交叉；外圈用极淡参考环暗示亲疏；连线旁标出具体称谓（木石前盟 / 金玉良缘 / 母子 / 姨甥女）；画布宽度铺满卡片、高度按层数自适应（人少不浪费屏幕）；支持拖拽平移与滚轮缩放。
- **视觉细节**：兴衰曲线短条改为标签外置，避免白字压在浅色背景上看不清；窄屏（≤ 680px）单独一套排版。
- **示例统一为 JSON**：旧版的 `honglou_result.py` 改为 `honglou.json`，与其余四个示例一致，可直接被 `--demo` 或外部工具读。

## 说明

- 报告里的“经典场景配图”来自网络链接，断网时图片不显示但卡片布局不变；其余模块零外链、完全离线可用。
- 报告内容由模型依据原文抽取，结论以原书为准。

## License

MIT
