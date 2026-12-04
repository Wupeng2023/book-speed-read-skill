#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_html.py — 把模型按模板返回的 JSON 渲染成单文件可视化速读 HTML。

用法：
    python render_html.py result.json -o report.html
    python render_html.py result.json                 # 打印 HTML 到 stdout
    python render_html.py --demo honglou -o demo.html  # 内置《红楼梦》示例跑通

输入 JSON 结构见 templates/*.json。本脚本只负责渲染，不调用模型；
模型产出 JSON 由宿主 Agent 按对应模板生成后传入。
"""
import argparse, json, html, sys, os, re

ESC = lambda s: html.escape(str(s if s is not None else ""))


# ---------- 内置 emoji 图标（零外链，永不失效） ----------
# 模块标题图标：按模块名关键词匹配，命中即前置
MODULE_EMOJI = [
    ("全书概览", "📊"), ("30 秒", "⏱️"), ("内容介绍", "📖"), ("一句话", "💡"),
    ("结构脉络", "🗂️"), ("结构思维导图", "🧠"), ("思维导图", "🧠"),
    ("故事大纲", "🎬"), ("大纲", "🎬"), ("人物卡片", "👥"), ("人物 / 作者", "👤"),
    ("人物", "👤"), ("关系图", "🕸️"), ("时间线", "🕰️"), ("兴衰", "📈"),
    ("核心观点", "⭐"), ("关键数据", "🔢"), ("建议动作", "✅"), ("风险", "⚠️"),
    ("关键事件", "🏛️"), ("史料价值", "📜"), ("作者与成书", "✍️"),
    ("金句", "✨"), ("适合谁", "🎯"), ("配图", "🖼️"), ("相关配图", "🖼️"),
    ("文物", "🖼️"), ("主旨", "🎯"),
]

# 大纲阶段图标（按 act 关键词）
ACT_EMOJI = [("开端", "🌱"), ("序幕", "🎭"), ("发展", "🌿"), ("转折", "⚡"),
             ("高潮", "🔥"), ("结局", "🏁"), ("尾声", "🍂"), ("背景", "🗺️")]

# 人物头像 emoji 轮询（按人物顺序，避免空头像）
PERSON_AVATAR = ["🧑", "👩", "🧔", "👨", "👵", "👴", "🧝", "👸", "🤴", "🧙"]

# 圈码序号 ①②③…⑳，超过 20 回退为 (n)
_CIRCLED = ["①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⑩",
            "⑪", "⑫", "⑬", "⑭", "⑮", "⑯", "⑰", "⑱", "⑲", "⑳"]

def circled(n):
    return _CIRCLED[n - 1] if 1 <= n <= len(_CIRCLED) else f"({n})"


def emoji_for(text, default="•"):
    for kw, em in MODULE_EMOJI:
        if kw in str(text):
            return em
    return default


def act_emoji(act):
    for kw, em in ACT_EMOJI:
        if kw in str(act):
            return em
    return "•"


def to_bullets(text):
    """把一长段介绍按句号/分号拆成短要点，返回 <li> 列表；短文本直接单条。"""
    text = str(text or "").strip()
    if not text:
        return ""
    parts = [p.strip(" 。；;，,") for p in re.split(r"[。；;]", text) if p.strip()]
    if len(parts) <= 1:
        return f'<p class="lead">{ESC(text)}</p>'
    return '<ul class="bullets">' + "".join(f"<li>{ESC(p)}</li>" for p in parts) + "</ul>"


def section_card(emoji, title, inner, no=None):
    num = f"{no} " if no else ""
    return (f'<div class="card"><h2><span class="ico">{emoji}</span>{num}{ESC(title)}</h2>'
            f"{inner}</div>")


def _as_list(v):
    """确保返回 list；None/非列表一律转成空列表。"""
    if v is None:
        return []
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        return [v]
    return [v]


def _clean_data(data):
    """渲染前归一化：把常见字段强制成期望类型，缺字段补空，避免模型返回类型不对而崩。
    只做类型兜底，不改写内容。"""
    if not isinstance(data, dict):
        data = {}
    for k in ("kpi", "tags", "outline", "characters", "timeline", "themes",
              "quotes", "mindmap", "gallery", "structure", "key_ideas",
              "characters_or_authors", "data_findings", "recommendations",
              "risks", "events", "rise_fall"):
        data[k] = _as_list(data.get(k))
    # kpi 每项至少有 num/lbl
    data["kpi"] = [{"num": str(i.get("num", "")), "lbl": str(i.get("lbl", ""))}
                   for i in data["kpi"] if isinstance(i, dict)]
    # 人物 relations 归一；只保留有 name 的人物
    chars = []
    for c in data["characters"]:
        if isinstance(c, dict) and c.get("name"):
            c["relations"] = [r for r in _as_list(c.get("relations"))
                              if isinstance(r, dict) and r.get("to")]
            chars.append(c)
    data["characters"] = chars
    # 各类列表项：只保留 dict 且含至少一个常用键，避免 KeyError
    def keep(items, need):
        out = []
        for it in items:
            if isinstance(it, dict) and any(it.get(k) for k in need):
                out.append(it)
        return out
    data["outline"] = keep(data["outline"], ["act", "summary"])
    data["timeline"] = keep(data["timeline"], ["when", "event", "year"])
    data["quotes"] = keep(data["quotes"], ["text", "chapter", "note"])
    data["rise_fall"] = keep(data["rise_fall"], ["stage", "label", "level"])
    data["structure"] = keep(data["structure"], ["section", "chapter", "summary", "key_point"])
    data["key_ideas"] = keep(data["key_ideas"], ["idea", "point", "evidence"])
    data["data_findings"] = keep(data["data_findings"], ["fact", "metric", "number", "value"])
    data["recommendations"] = keep(data["recommendations"], ["action", "priority", "reason"])
    data["risks"] = keep(data["risks"], ["risk", "response", "mitigation", "impact"])
    data["events"] = keep(data["events"], ["event", "evidence", "when"])
    # gallery 只保留有 src 的项
    data["gallery"] = [g for g in data["gallery"]
                       if isinstance(g, dict) and g.get("src")]
    return data

# ---------- 关系图自动分层布局 ----------
# 关系类型 -> 线型 class
REL_CLASS = {
    "爱情": "love", "真爱": "love", "恋人": "love",
    "婚姻": "marry", "夫妻": "marry",
    "亲属": "rel-line", "祖孙": "rel-line", "母子": "rel-line",
    "父女": "rel-line", "姨甥": "rel-line", "表亲": "rel-line",
    "主仆": "rel-line", "庇护": "rel-line", "敌对": "rel-line",
}

def layout_relations(characters, core_name=None):
    """
    把人物按关系分层，返回 (nodes[{name,sub,x,y,core}], edges[{a,b,cls,label}])。
    简化分层：core 居中；其直接亲属/配偶/恋人围绕一圈；其余放外圈。
    坐标基于 viewBox 960x520。
    """
    characters = [c for c in characters if isinstance(c, dict) and c.get("name")]
    if not characters:
        return [], []
    by_name = {c["name"]: c for c in characters}
    # 收集所有边
    edges = []
    seen = set()
    for c in characters:
        for r in c.get("relations", []):
            a, b = c["name"], r.get("to")
            if not b or b not in by_name:
                continue
            key = tuple(sorted([a, b]))
            if key in seen:
                continue
            seen.add(key)
            edges.append({"a": a, "b": b, "cls": REL_CLASS.get(r.get("type", ""), "rel-line"),
                          "label": r.get("note", "")})

    # 选核心：用户指定，否则找 relations 最多者
    if not core_name or core_name not in by_name:
        core_name = max(characters, key=lambda c: len(c.get("relations", [])))["name"]

    # 邻接
    adj = {c["name"]: set() for c in characters}
    for e in edges:
        adj[e["a"]].add(e["b"])
        adj[e["b"]].add(e["a"])

    # BFS 分层（从核心可达的节点）
    layers = {core_name: 0}
    queue = [core_name]
    while queue:
        n = queue.pop(0)
        for nb in adj[n]:
            if nb not in layers:
                layers[nb] = layers[n] + 1
                queue.append(nb)
    # 到不了核心的孤立节点单独成组，放底部一行，避免绕顶/穿线
    isolated = [c["name"] for c in characters if c["name"] not in layers]

    # 每层环形排布（可达节点）
    W, H = 960, 520
    cx, cy = W / 2, 230
    ring_r = {0: 0, 1: 115, 2: 205}
    groups = {}
    for name, lv in layers.items():
        groups.setdefault(lv, []).append(name)

    pos = {}
    import math
    for lv, names in groups.items():
        r = ring_r.get(lv, 205)
        n = len(names)
        if n == 1:
            if lv == 0:
                pos[names[0]] = (cx, cy)
            else:
                pos[names[0]] = (cx, cy - r)
            continue
        for i, name in enumerate(names):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            pos[name] = (cx + r * math.cos(ang), cy + r * math.sin(ang) * 0.72)

    # 孤立节点：底部水平一排
    if isolated:
        n = len(isolated)
        gap = min(150, (W - 120) / max(n, 1))
        start = cx - gap * (n - 1) / 2
        for i, name in enumerate(isolated):
            pos[name] = (start + gap * i, 470)

    nodes = []
    for c in characters:
        x, y = pos[c["name"]]
        sub = c.get("role", "")
        nodes.append({"name": c["name"], "sub": sub, "x": x, "y": y,
                      "core": c["name"] == core_name})
    return nodes, edges


def render_rel_svg(characters, core_name=None):
    if not characters:
        return ""
    nodes, edges = layout_relations(characters, core_name)
    parts = ['<svg class="rel-svg" viewBox="0 0 960 520" xmlns="http://www.w3.org/2000/svg">']
    # 连线
    for e in edges:
        a = next(n for n in nodes if n["name"] == e["a"])
        b = next(n for n in nodes if n["name"] == e["b"])
        mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
        parts.append(
            f'<path class="rel-line {e["cls"]}" d="M{a["x"]:.0f} {a["y"]:.0f} Q{mx:.0f} {my:.0f} {b["x"]:.0f} {b["y"]:.0f}"/>')
    # 节点
    for n in nodes:
        r = 40 if n["core"] else 30
        cls = "rel-node core" if n["core"] else "rel-node"
        parts.append(f'<circle class="{cls}" cx="{n["x"]:.0f}" cy="{n["y"]:.0f}" r="{r}"/>')
        parts.append(f'<text class="rel-label" x="{n["x"]:.0f}" y="{n["y"]-2:.0f}">{ESC(n["name"])}</text>')
        if n["sub"]:
            parts.append(f'<text class="rel-sub" x="{n["x"]:.0f}" y="{n["y"]+16:.0f}">{ESC(n["sub"][:10])}</text>')
    parts.append("</svg>")
    svg = "".join(parts)
    # 可拖拽平移 + 滚轮/按钮缩放的容器
    return (
        '<div class="rel-stage" id="relStage">'
        '<div class="rel-controls">'
        '<button type="button" class="rel-btn" data-zoom="in" title="放大">＋</button>'
        '<button type="button" class="rel-btn" data-zoom="out" title="缩小">－</button>'
        '<button type="button" class="rel-btn" data-zoom="reset" title="复位">⟲</button>'
        '<span class="rel-hint">拖动平移 · 滚轮缩放 · 点按钮缩放/复位</span>'
        '</div>'
        '<div class="rel-viewport">'
        '<div class="rel-canvas">' + svg + '</div>'
        '</div></div>'
    )


# ---------- 配图廊 ----------
def render_gallery(images, heading="经典场景配图（先混个脸熟）", numbered=False):
    """images: [{src, title, caption}]。numbered=False 时自带卡片标题；
    numbered=True 时只返回 gallery 容器，由调用方用 card() 包编号标题。"""
    if not images:
        return ""
    cards = []
    for im in images:
        src = ESC(im.get("src", ""))
        title = ESC(im.get("title", ""))
        cap = ESC(im.get("caption", ""))
        cards.append(
            f'<div class="fig"><img src="{src}" alt="{title}" loading="lazy" '
            f'onerror="this.parentElement.classList.add(\'img-fail\')">'
            f'<div class="cap"><b>{title}</b><span>{cap}</span></div></div>')
    inner = '<div class="gallery">' + "".join(cards) + "</div>"
    if numbered:
        return inner
    return ('<div class="card"><h2><span class="ico">🖼️</span>' + ESC(heading) + '</h2>' + inner + "</div>")


# ---------- 可折叠思维导图 ----------
def render_mindmap(root_title, branches):
    """branches: [{title, items:[...]}] 或 [{title, children:[{title,items}]}]"""
    out = ['<div class="mind">',
           f'<div class="mind-root"><div>{ESC(root_title)}</div></div>',
           '<div class="mind-branches">']
    for b in branches:
        items = b.get("items", [])
        children = b.get("children", [])
        out.append('<div class="mind-branch open">')
        out.append(f'<h4 class="mind-toggle" data-toggle>{ESC(b.get("title",""))} <span class="caret">▸</span></h4>')
        out.append('<div class="mind-body">')
        if items:
            out.append("<ul>" + "".join(f"<li>{ESC(it)}</li>" for it in items) + "</ul>")
        for ch in children:
            out.append(f'<div class="mind-sub"><b>{ESC(ch.get("title",""))}</b><ul>'
                       + "".join(f"<li>{ESC(it)}</li>" for it in ch.get("items", [])) + "</ul></div>")
        out.append("</div></div>")
    out.append("</div></div>")
    return "".join(out)


# ---------- 各体裁渲染 ----------
def kpi_block(data, heading="全书概览"):
    items = data.get("kpi") or []
    if not items:
        return ""
    cells = "".join(
        f'<div><div class="num">{ESC(i["num"])}</div><div class="lbl">{ESC(i["lbl"])}</div></div>'
        for i in items)
    tags = "".join(f'<span class="tag">{ESC(t)}</span>' for t in data.get("tags", []))
    return section_card("📊", heading, f'<div class="kpi">{cells}</div><div class="pill-row">{tags}</div>')


def render_fiction(data):
    h = []
    h.append(kpi_block(data, "① 全书概览"))
    # 30 秒速读紧接全书概览，让读者先抓总览
    if data.get("thirty_sec_summary"):
        h.append(section_card("⏱️", "② 30 秒速读",
                              f'<p class="lead">{ESC(data["thirty_sec_summary"])}</p>'))
    h.append(section_card("📖", "③ 内容介绍",
                          to_bullets(data.get("intro", ""))
                          + f'<h3>💡 一句话故事</h3><p class="lead logline">{ESC(data.get("logline",""))}</p>'))
    # 配图廊（纳入统一编号）
    if data.get("gallery"):
        h.append(section_card("🖼️", "④ 经典场景配图（先混个脸熟）",
                              render_gallery(data["gallery"], numbered=True)))
    # 大纲（每阶段配 emoji）
    ol = "".join(
        f'<li><span class="act-em">{act_emoji(o.get("act",""))}</span>'
        f'<b>{ESC(o.get("act",""))}：</b>{ESC(o.get("summary",""))}</li>'
        for o in data.get("outline", []))
    h.append(section_card("🎬", "⑤ 故事大纲", f'<ol class="outline">{ol}</ol>'))
    # 人物卡（头像 emoji + 图标化字段）
    cards = []
    for idx, c in enumerate(data.get("characters", [])):
        av = PERSON_AVATAR[idx % len(PERSON_AVATAR)]
        rel = "；".join(f'{ESC(r.get("to",""))}（{ESC(r.get("type",""))}）' for r in c.get("relations", []))
        cards.append(
            f'<div class="person"><div class="p-head"><span class="avatar">{av}</span>'
            f'<div><div class="name">{ESC(c["name"])}</div>'
            f'<div class="role">{ESC(c.get("role",""))}</div></div></div>'
            f'<p><span class="fi">🎯 目标</span>{ESC(c.get("goal",""))}</p>'
            f'<p><span class="fi">🪞 弱点</span>{ESC(c.get("flaw",""))}</p>'
            f'<p><span class="fi">🧭 命运</span>{ESC(c.get("arc",""))}</p>'
            f'<p class="muted">🔗 关系：{rel}</p></div>')
    h.append(section_card("👥", "⑥ 主要人物卡片", '<div class="person-grid">'
             + "".join(cards) + "</div>"))
    if data.get("extra_people_note"):
        h.append(f'<h3>👥 其他群像</h3><p class="muted">{ESC(data["extra_people_note"])}</p>')
    h.append('<h3>🕸️ 人物关系图（自动分层）</h3><div class="rel-wrap">'
             + render_rel_svg(data.get("characters", []), data.get("core_name"))
             + '<div class="rel-legend"><span><i class="lg-line love"></i>爱情/真情</span>'
               '<span><i class="lg-line marry"></i>婚姻/夫妻</span>'
               '<span><i class="lg-line"></i>亲属/主仆/庇护</span></div></div></div>')
    # 兴衰曲线 + 情节时间线（同属第⑦节）
    rf = data.get("rise_fall", [])
    tl = "".join(
        f'<div class="tl-item"><div class="tl-time">🕰️ {ESC(t.get("when",""))}</div><div class="tl-text">{ESC(t.get("event",""))}</div></div>'
        for t in data.get("timeline", []))
    rf_rows = ""
    if rf:
        rf_rows = "".join(
            f'<div class="rf-row"><div class="rf-stage">{ESC(r.get("stage",""))}</div>'
            f'<div class="rf-bar-wrap"><div class="rf-bar" style="width:{r.get("level",0)}%;background:{r.get("color","#b07a2a")}">{ESC(r.get("label",""))}</div></div>'
            f'<div class="rf-note">{ESC(r.get("note",""))}</div></div>' for r in rf)
    timeline_block = f'<h3>🕰️ 情节时间线</h3><div class="timeline">{tl}</div>' if tl else ""
    if rf_rows or tl:
        h.append(section_card("📈", "⑦ 情节时间线 · 兴衰曲线",
                              (f'<div class="rise-fall">{rf_rows}</div>' if rf_rows else "")
                              + timeline_block))
    # 思维导图
    h.append(section_card("🧠", "⑧ 全书结构思维导图（点击分支展开）",
                          render_mindmap(data.get("title", ""), data.get("mindmap", []))))
    # 金句
    qt = "".join(
        f'<tr><td>✨ {ESC(q.get("text",""))}</td><td>{ESC(q.get("chapter",""))}</td><td>{ESC(q.get("note",""))}</td></tr>'
        for q in data.get("quotes", []))
    if qt:
        h.append(section_card("✨", "⑨ 金句摘录（带出处）",
                              '<table><tr><th>名句</th><th>出处</th><th>解读</th></tr>' + qt + "</table>"))
    return "".join(h)


def _num(it, key):
    """安全取一个可能是数字/字符串的字段。"""
    v = it.get(key)
    return "" if v is None else str(v)


def render_generic(data):
    """非虚构 / 商业 / 历史的统一渲染。模块按编号顺序，缺字段自动隐藏。"""
    h = []
    n = [0]  # 模块计数器，用可变对象便于闭包自增

    def next_no():
        n[0] += 1
        return circled(n[0])

    def card(title, inner, emoji=None):
        em = emoji or emoji_for(title, "📌")
        return f'<div class="card"><h2><span class="ico">{em}</span>{next_no()} {ESC(title)}</h2>{inner}</div>'

    # ① 全书概览（KPI + 标签），纳入统一编号；无 kpi 则不占号
    if data.get("kpi"):
        h.append(kpi_block(data, f"{next_no()} 全书概览"))

    # ② 30 秒速读
    if data.get("thirty_sec_summary"):
        h.append(card("30 秒速读", f'<p class="lead">{ESC(data["thirty_sec_summary"])}</p>', "⏱️"))

    # ③ 内容介绍
    intro = data.get("intro") or data.get("background")
    if intro:
        h.append(card("内容介绍", to_bullets(intro), "📖"))

    # 商业：一句话结论 / 适合谁
    if data.get("core_conclusion"):
        h.append(card("一句话结论", f'<p class="lead logline">{ESC(data["core_conclusion"])}</p>', "💡"))
    if data.get("audience_fit"):
        h.append(card("适合谁读", to_bullets(data["audience_fit"]), "🎯"))

    # 配图廊（标题按体裁区分，纳入统一编号）
    gal_heading = {"nonfiction": "相关配图", "business": "配图 / 图表",
                   "history": "文物与场景配图"}.get(data.get("genre"), "配图")
    gal_body = render_gallery(data.get("gallery", []), gal_heading, numbered=True)
    if gal_body:
        h.append(card(gal_heading, gal_body, "🖼️"))

    # 结构脉络（非虚构 structure / 商业 outline / 历史作者成书）
    struct = data.get("structure") or data.get("outline")
    if struct:
        rows = "".join(
            f'<tr><td>🗂️ {ESC(_num(s,"section") or _num(s,"chapter"))}</td>'
            f'<td>{ESC(_num(s,"summary") or _num(s,"key_point"))}</td></tr>'
            for s in struct)
        h.append(card("结构脉络",
                      '<table><tr><th>部分</th><th>要点</th></tr>' + rows + "</table>", "🗂️"))

    # 历史：作者与成书（provenance）单独成卡
    prov = data.get("author_and_provenance")
    if isinstance(prov, dict) and any(prov.values()):
        rows = "".join(
            f'<tr><td>✍️ {ESC(k)}</td><td>{ESC(prov[k])}</td></tr>'
            for k in ["author", "written_when", "version", "source"] if prov.get(k))
        h.append(card("作者与成书", "<table>" + rows + "</table>", "✍️"))

    # 核心观点（非虚构）
    if data.get("key_ideas"):
        rows = "".join(
            f'<tr><td><b>⭐ {ESC(_num(i,"idea"))}</b></td>'
            f'<td>{ESC(_num(i,"evidence"))}</td>'
            f'<td>{ESC(_num(i,"interpretation"))}</td></tr>'
            for i in data["key_ideas"])
        h.append(card("核心观点（附原文依据）",
                      '<table><tr><th>观点</th><th>原文依据</th><th>大白话解读</th></tr>' + rows + "</table>", "⭐"))

    # 商业：关键数据
    if data.get("data_findings"):
        rows = "".join(
            f'<tr><td>🔢 {ESC(_num(d,"fact"))}</td>'
            f'<td class="num-cell">{ESC(_num(d,"number"))}</td>'
            f'<td>{ESC(_num(d,"source"))}</td></tr>'
            for d in data["data_findings"])
        h.append(card("关键数据（带来源）",
                      '<table><tr><th>发现</th><th>数字</th><th>出处</th></tr>' + rows + "</table>", "🔢"))

    # 商业：建议动作（按优先级配色）
    if data.get("recommendations"):
        cards = []
        pri_cls = {"高": "pri-high", "中": "pri-mid", "低": "pri-low"}
        for r in data["recommendations"]:
            pc = pri_cls.get(_num(r, "priority"), "")
            cards.append(
                f'<div class="rec"><span class="pri {pc}">{ESC(_num(r,"priority"))}</span>'
                f'<b>✅ {ESC(_num(r,"action"))}</b>'
                f'<p class="muted">依据：{ESC(_num(r,"reason"))}</p></div>')
        h.append(card("建议动作（按优先级）", '<div class="rec-grid">' + "".join(cards) + "</div>", "✅"))

    # 商业：风险
    if data.get("risks"):
        rows = "".join(
            f'<tr><td><b>⚠️ {ESC(_num(r,"risk"))}</b></td>'
            f'<td>{ESC(_num(r,"impact"))}</td>'
            f'<td>{ESC(_num(r,"mitigation"))}</td></tr>'
            for r in data["risks"])
        h.append(card("风险与应对",
                      '<table><tr><th>风险</th><th>影响</th><th>应对</th></tr>' + rows + "</table>", "⚠️"))

    # 历史：关键事件（含史料依据/是否有争议）
    if data.get("events"):
        rows = "".join(
            f'<tr><td><b>🏛️ {ESC(_num(e,"event"))}</b></td>'
            f'<td>{ESC(_num(e,"evidence"))}</td>'
            f'<td>{"⚠️ 存疑" if e.get("contested") else "✔ 有据"}</td></tr>'
            for e in data["events"])
        h.append(card("关键事件（史料依据）",
                      '<table><tr><th>事件</th><th>史料依据</th><th>可信度</th></tr>' + rows + "</table>", "🏛️"))

    # 人物 / 作者（头像 emoji）
    ppl = data.get("characters_or_authors") or data.get("characters")
    if ppl:
        cards = []
        for idx, p in enumerate(ppl):
            av = PERSON_AVATAR[idx % len(PERSON_AVATAR)]
            ident = _num(p, "identity") or _num(p, "role")
            extra = _num(p, "viewpoint") or _num(p, "arc") or _num(p, "role")
            # 若 extra 与 ident 同源重复则不重复显示
            if extra and ident and extra == ident:
                extra = ""
            cards.append(
                f'<div class="person"><div class="p-head"><span class="avatar">{av}</span>'
                f'<div><div class="name">{ESC(_num(p,"name"))}</div>'
                f'<div class="role">{ESC(ident)}</div></div></div>'
                + (f'<p>💬 {ESC(extra)}</p>' if extra else "") + "</div>")
        h.append(card("人物 / 作者", '<div class="person-grid">' + "".join(cards) + "</div>", "👤"))

    # 时间线
    if data.get("timeline"):
        tl = "".join(
            f'<div class="tl-item"><div class="tl-time">🕰️ {ESC(_num(t,"year") or _num(t,"when"))}</div>'
            f'<div class="tl-text">{ESC(_num(t,"event"))}</div></div>'
            for t in data["timeline"])
        h.append(card("时间线", f'<div class="timeline">{tl}</div>", "🕰️"))

    # 主旨思想
    if data.get("themes"):
        th = "".join(f'<span class="tag">🎯 {ESC(t)}</span>' for t in data["themes"])
        h.append(card("主旨思想", f'<div class="pill-row">{th}</div>", "🎯"))

    # 历史：史料价值
    if data.get("historical_value"):
        h.append(card("史料价值与争议", to_bullets(data["historical_value"]), "📜"))

    # 思维导图
    if data.get("mindmap"):
        h.append(card("结构思维导图（点击分支展开）",
                      render_mindmap(data.get("title", ""), data["mindmap"]), "🧠"))

    # 金句
    if data.get("quotes"):
        qt = "".join(
            f'<tr><td>✨ {ESC(_num(q,"text"))}</td><td>{ESC(_num(q,"note"))}</td></tr>'
            for q in data["quotes"])
        h.append(card("金句摘录",
                      '<table><tr><th>名句</th><th>解读</th></tr>' + qt + "</table>", "✨"))

    return "".join(h)


CSS = """
:root{--bg:#f6f4ef;--card:#fff;--ink:#1f2328;--sub:#57606a;--line:#e5e1d8;
--accent:#8b5e3c;--accent-soft:#f0e6d9;--tag:#eef2f7;--tag-ink:#3a4658;--good:#2f7d5b;--warn:#b07a2a;}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--ink);line-height:1.7}
.wrap{max-width:1100px;margin:0 auto;padding:32px 20px 80px}header h1{font-size:28px;margin:0 0 6px}header p{color:var(--sub);margin:0}
.badge{display:inline-block;background:var(--accent-soft);color:var(--accent);padding:2px 10px;border-radius:999px;font-size:12px;margin-right:6px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px;margin:18px 0;box-shadow:0 1px 3px rgba(0,0,0,.04)}
.card h2{font-size:19px;margin:0 0 12px;border-left:4px solid var(--accent);padding-left:10px;display:flex;align-items:center;gap:8px}.card h3{font-size:15px;margin:16px 0 8px;color:var(--accent)}
.ico{font-size:20px;line-height:1;flex:0 0 auto}
.lead{font-size:15px;margin:6px 0}.logline{font-weight:700;color:var(--accent);font-size:16px}
.bullets{margin:8px 0;padding-left:22px}.bullets li{margin:7px 0;font-size:14.5px;line-height:1.7}
.act-em{margin-right:6px;font-size:15px}
.p-head{display:flex;align-items:center;gap:10px;margin-bottom:8px}.avatar{font-size:30px;line-height:1;background:var(--accent-soft);width:48px;height:48px;border-radius:12px;display:flex;align-items:center;justify-content:center;flex:0 0 auto}
.fi{display:inline-block;color:var(--accent);font-weight:700;margin-right:6px}
.tag{display:inline-block;background:var(--tag);color:var(--tag-ink);padding:2px 9px;border-radius:6px;font-size:12px;margin:2px 4px 2px 0}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{border:1px solid var(--line);padding:10px 12px;text-align:left;vertical-align:top}th{background:#faf6ef;font-weight:600}
.person-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}.person{border:1px solid var(--line);border-radius:12px;padding:14px;background:#fff}
.person .name{font-weight:700;font-size:16px;margin-bottom:2px}.person .role{color:var(--accent);font-size:12px}.person p{margin:6px 0;font-size:13.5px;color:var(--sub)}
.timeline{position:relative;padding-left:24px}.timeline::before{content:"";position:absolute;left:8px;top:0;bottom:0;width:2px;background:var(--line)}
.tl-item{position:relative;margin-bottom:16px}.tl-item::before{content:"";position:absolute;left:-21px;top:8px;width:12px;height:12px;border-radius:50%;background:var(--accent)}
.tl-time{font-weight:700;color:var(--accent);font-size:13px}.tl-text{font-size:14px}.outline li{margin:6px 0}.muted{color:var(--sub);font-size:13px}
.kpi{display:flex;gap:14px;flex-wrap:wrap;margin:8px 0}.kpi div{background:var(--accent-soft);padding:10px 16px;border-radius:10px;flex:1;min-width:150px;text-align:center}.kpi .num{font-size:22px;font-weight:700;color:var(--accent)}.kpi .lbl{font-size:12px;color:var(--sub)}.pill-row{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.rel-wrap{position:relative;margin:10px 0}.rel-svg{width:100%;height:auto;display:block}
.rel-node{fill:#fff;stroke:var(--accent);stroke-width:1.5}.rel-node.core{fill:var(--accent-soft);stroke:var(--accent);stroke-width:2.5}
.rel-label{font-size:14px;font-weight:700;fill:var(--ink);text-anchor:middle}.rel-sub{font-size:11.5px;fill:var(--sub);text-anchor:middle}
.rel-line{stroke:#b9a487;stroke-width:1.6;fill:none}.rel-line.love{stroke:#c0504d;stroke-width:2.2;stroke-dasharray:6 4}.rel-marry{stroke:#6b7d99;stroke-width:2}
.rel-legend{display:flex;gap:18px;flex-wrap:wrap;margin-top:10px;font-size:12.5px;color:var(--sub)}.rel-legend span{display:inline-flex;align-items:center;gap:6px}
.lg-line{display:inline-block;width:26px;height:0;border-top:2px solid #b9a487}.lg-line.love{border-top:2px dashed #c0504d}.lg-line.marry{border-top:2px solid #6b7d99}
/* 关系图可拖拽缩放 */
.rel-stage{margin:10px 0}
.rel-controls{display:flex;align-items:center;gap:8px;margin-bottom:8px;flex-wrap:wrap}
.rel-btn{background:#fff;border:1px solid var(--line);border-radius:8px;width:34px;height:34px;font-size:17px;cursor:pointer;color:var(--accent);line-height:1}
.rel-btn:hover{background:var(--accent-soft)}
.rel-hint{font-size:12px;color:var(--sub)}
.rel-viewport{overflow:hidden;cursor:grab;border:1px solid var(--line);border-radius:12px;background:#fbf9f4;touch-action:none}
.rel-viewport.dragging{cursor:grabbing}
.rel-canvas{transform-origin:0 0;transition:transform .08s ease-out;width:960px;max-width:none}
/* 配图廊 */
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px;margin:12px 0}
.fig{border:1px solid var(--line);border-radius:12px;overflow:hidden;background:#fff}
.fig img{width:100%;height:180px;object-fit:cover;display:block;background:#f1ece2}
.fig.img-fail img{visibility:hidden;height:120px}
.fig .cap{padding:10px 12px}.fig .cap b{display:block;font-size:14px;margin-bottom:3px}
.fig .cap span{font-size:12.5px;color:var(--sub);display:block;line-height:1.5}
.rise-fall{margin:12px 0}.rf-row{display:flex;align-items:center;gap:12px;margin:10px 0}.rf-stage{flex:0 0 120px;font-size:13px;font-weight:700;color:var(--accent)}
.rf-bar-wrap{flex:1;background:#f1ece2;border-radius:999px;height:26px;overflow:hidden}.rf-bar{height:100%;border-radius:999px;display:flex;align-items:center;padding-left:12px;color:#fff;font-size:12.5px;white-space:nowrap}
.rf-note{flex:0 0 170px;font-size:12.5px;color:var(--sub)}
.mind{margin:10px 0}.mind-root{display:flex;justify-content:center;margin-bottom:8px}.mind-root>div{background:var(--accent);color:#fff;padding:10px 22px;border-radius:999px;font-weight:700;font-size:16px}
.mind-branches{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-top:18px}.mind-branch{border:1px solid var(--line);border-top:3px solid var(--accent);border-radius:12px;padding:14px;background:#fff}
.mind-toggle{margin:0;cursor:pointer;font-size:15px;color:var(--accent);user-select:none}.caret{display:inline-block;transition:transform .2s;font-size:12px}.mind-branch.open .caret{transform:rotate(90deg)}
.mind-body{display:none;margin-top:8px}.mind-branch.open .mind-body{display:block}.mind-branch ul{margin:6px 0 0;padding-left:18px;font-size:13.5px;color:var(--sub)}.mind-branch li{margin:5px 0}.mind-sub{margin-top:8px;font-size:13.5px}.mind-sub ul{margin-top:4px}
/* 商业：建议动作卡片 + 优先级 */
.rec-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}
.rec{border:1px solid var(--line);border-radius:12px;padding:14px;background:#fff}
.rec b{font-size:14.5px;display:block;margin:6px 0}
.pri{display:inline-block;font-size:12px;font-weight:700;padding:2px 10px;border-radius:999px;color:#fff}
.pri-high{background:#c0504d}.pri-mid{background:#b07a2a}.pri-low{background:#6b7d99}
.num-cell{font-weight:700;color:var(--accent);white-space:nowrap}
"""

JS = """
document.querySelectorAll('.mind-toggle').forEach(function(t){
  t.addEventListener('click',function(){t.parentElement.classList.toggle('open');});
});
// 思维导图默认全部展开（渲染时已带 open），点击分支标题即可折叠/展开

// ===== 关系图：拖拽平移 + 滚轮/按钮缩放 =====
(function(){
  var stage=document.getElementById('relStage');
  if(!stage) return;
  var viewport=stage.querySelector('.rel-viewport');
  var canvas=stage.querySelector('.rel-canvas');
  var scale=1, tx=0, ty=0;
  function apply(){ canvas.style.transform='translate('+tx+'px,'+ty+'px) scale('+scale+')'; }
  function clampScale(s){ return Math.min(4, Math.max(0.6, s)); }
  function zoomAt(factor, cx, cy){
    var rect=viewport.getBoundingClientRect();
    cx = cx===undefined?rect.width/2:cx;
    cy = cy===undefined?rect.height/2:cy;
    var ns=clampScale(scale*factor);
    var k=ns/scale;
    tx=cx-(cx-tx)*k; ty=cy-(cy-ty)*k; scale=ns; apply();
  }
  stage.querySelectorAll('[data-zoom]').forEach(function(btn){
    btn.addEventListener('click',function(){
      var z=btn.getAttribute('data-zoom');
      if(z==='in') zoomAt(1.25);
      else if(z==='out') zoomAt(0.8);
      else { scale=1; tx=0; ty=0; apply(); }
    });
  });
  viewport.addEventListener('wheel',function(e){
    e.preventDefault();
    var rect=viewport.getBoundingClientRect();
    zoomAt(e.deltaY<0?1.12:0.89, e.clientX-rect.left, e.clientY-rect.top);
  },{passive:false});
  var dragging=false, sx=0, sy=0, ox=0, oy=0;
  viewport.addEventListener('pointerdown',function(e){
    dragging=true; sx=e.clientX; sy=e.clientY; ox=tx; oy=ty;
    viewport.classList.add('dragging'); viewport.setPointerCapture(e.pointerId);
  });
  viewport.addEventListener('pointermove',function(e){
    if(!dragging) return;
    tx=ox+(e.clientX-sx); ty=oy+(e.clientY-sy); apply();
  });
  function end(){ dragging=false; viewport.classList.remove('dragging'); }
  viewport.addEventListener('pointerup',end);
  viewport.addEventListener('pointercancel',end);
  apply();
})();
"""


def build(data):
    data = _clean_data(data)
    body = render_fiction(data) if data.get("genre") == "fiction" else render_generic(data)
    title = ESC(data.get("title", "书籍速读报告"))
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0"><title>{title} · 速读报告</title>
<style>{CSS}</style></head><body><div class="wrap">
<header><h1>📚 {title}</h1><p>AI 速读报告 · 由 book-speed-read 生成，供快速了解内容，结论以原文为准。</p></header>
{body}
<p class="muted" style="text-align:center;margin-top:20px">book-speed-read · 作者 wupeng · 数据由模型依据原文抽取，如与原文有出入以原文为准。</p>
</div><script>{JS}</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json_path", nargs="?")
    ap.add_argument("-o", "--out")
    ap.add_argument("--demo", choices=["honglou", "littleprince"])
    args = ap.parse_args()

    if args.demo == "honglou":
        import importlib.util
        demo_path = os.path.join(os.path.dirname(__file__), "..", "examples", "honglou_result.py")
        spec = importlib.util.spec_from_file_location("honglou_result", demo_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        data = mod.DATA
    elif args.demo == "littleprince":
        demo_path = os.path.join(os.path.dirname(__file__), "..", "examples", "littleprince.json")
        with open(demo_path, encoding="utf-8") as f:
            data = json.load(f)
    else:
        if not args.json_path:
            raise SystemExit("请提供结果 JSON 路径，或用 --demo honglou")
        with open(args.json_path, encoding="utf-8") as f:
            data = json.load(f)

    html_out = build(data)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(html_out)
        print(f"已写出 {args.out}")
    else:
        sys.stdout.write(html_out)


if __name__ == "__main__":
    main()
