#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract.py — 把本地文件或网页链接解析为纯文本，并按章节/固定字数切块。

用法：
    python extract.py file.pdf                  # 解析本地文件，打印纯文本
    python extract.py book.epub --chunks        # 输出切块 JSON
    python extract.py --url https://...          # 抓取网页正文
    python extract.py book.txt --max-chars 6000 --chunks

支持格式：.txt .md .pdf .epub .docx（依赖可选库，缺失时给出明确提示）
输出：默认打印纯文本；加 --chunks 打印
    {"title":..., "total_chars":..., "chunks":[{"index":,"heading":,"char_start":,"char_end":,"text":}]}
"""
import argparse, json, re, sys, os

MIN_TEXT_CHARS = 30


def ensure_text(text, label="内容"):
    """有效文字过少时直接报错，避免把空文本送进模型后凭空编造报告。"""
    clean = re.sub(r"\s+", "", text or "")
    if len(clean) < MIN_TEXT_CHARS:
        raise SystemExit(
            f"{label}仅提取到 {len(clean)} 个有效字符，可能是扫描版 PDF、图片型 EPUB/DOCX "
            "或抓取失败的网页。请先做 OCR（如 ocrmypdf）或改用粘贴文本，"
            "不要直接生成速读报告。")
    return text


# ---------- 本地文件读取 ----------
def read_text(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".txt", ".md"):
        for enc in ("utf-8", "gbk", "utf-16"):
            try:
                with open(path, encoding=enc) as f:
                    return f.read()
            except (UnicodeDecodeError, FileNotFoundError):
                continue
        raise SystemExit(f"无法解码 {path}，请转存为 UTF-8 的 .txt/.md")
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise SystemExit("解析 PDF 需要 pypdf：pip install pypdf")
        r = PdfReader(path)
        return "\n".join((p.extract_text() or "") for p in r.pages)
    if ext == ".epub":
        try:
            import ebooklib
            from ebooklib import epub
            from bs4 import BeautifulSoup
        except ImportError:
            raise SystemExit("解析 EPUB 需要 ebooklib + beautifulsoup4：pip install ebooklib beautifulsoup4")
        book = epub.read_epub(path)
        parts = []
        for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
            soup = BeautifulSoup(item.get_content(), "html.parser")
            parts.append(soup.get_text("\n"))
        return "\n".join(parts)
    if ext == ".docx":
        try:
            import docx
        except ImportError:
            raise SystemExit("解析 DOCX 需要 python-docx：pip install python-docx")
        d = docx.Document(path)
        return "\n".join(p.text for p in d.paragraphs)
    raise SystemExit(f"暂不支持的格式 {ext}，请先转成 .txt/.md，或粘贴文本")


# ---------- 网页抓取：启发式抽取正文 ----------
# 明显非正文的容器，直接移除
NOISE_SELECTORS = [
    "script", "style", "nav", "footer", "header", "aside", "noscript",
    "form", "button", "iframe", "svg", "canvas",
]
# 常见正文容器 class/id 关键词，命中优先
BODY_HINTS = ("article", "main", "content", "post", "article-content",
              "entry-content", "rich-text", "markdown-body", "chapter", "book")


def _node_text_len(node):
    return len(re.sub(r"\s+", "", node.get_text(" ")))


def fetch_url(url):
    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError:
        raise SystemExit("抓取网页需要 requests + beautifulsoup4：pip install requests beautifulsoup4")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    try:
        r = requests.get(url, headers=headers, timeout=20, allow_redirects=True)
        r.raise_for_status()
    except Exception as e:
        raise SystemExit(f"网页抓取失败（{type(e).__name__}）：{e}\n"
                         "该链接可能反爬或无法访问，请改用粘贴文本或上传文件。")
    # 编码：优先 apparent_encoding，再退 UTF-8
    r.encoding = r.apparent_encoding or "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")

    title = soup.title.get_text(strip=True) if soup.title else url

    for tag in soup(NOISE_SELECTORS):
        tag.decompose()

    # 1) 先找带正文语义标签
    candidates = []
    for sel in ("article", "main"):
        candidates.extend(soup.find_all(sel))
    # 2) 再按 class/id 关键词找容器
    for node in soup.find_all(("div", "section", "td")):
        cls = " ".join(node.get("class", [])) + " " + (node.get("id") or "")
        if any(h in cls.lower() for h in BODY_HINTS):
            candidates.append(node)

    best, best_len = None, 0
    for node in candidates:
        L = _node_text_len(node)
        if L > best_len:
            best, best_len = node, L

    if best and best_len >= 200:
        text = best.get_text("\n")
    else:
        # 兜底：body 全文，再压掉多余空行
        body = soup.body or soup
        text = body.get_text("\n")

    # 去掉每行过长的连续空白、广告/订阅提示常见尾缀
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    text = "\n".join(lines)
    return title, text


# ---------- 切块 ----------
HEADING_RE = re.compile(
    r"(^\s*("
    r"第[0-9一二三四五六七八九十百千零]+(?:回|章|节|卷|部|篇)(?![的事])"
    r"|Chapter\s+\d+|chapter\s+\d+"
    r"|[\u4e00-\u9fa5]{1,4}、"
    r")\s*[：:．.、\s].*$)", re.M)


def _split_long(seg, max_chars):
    """单个超长章节按段落、再按句子二次切分，尽量在句号/换行处断开。
    短段落尽量合并进同一块，避免一个句子一块。"""
    if len(seg) <= max_chars:
        return [seg]
    pieces, buf = [], ""
    paras = [p.strip() for p in seg.split("\n") if p.strip()]
    for para in paras:
        if len(para) > max_chars:
            # 单段本身超长：先把已攒的 flush，再按句读切
            if buf:
                pieces.append(buf.strip())
                buf = ""
            for sent in re.split(r"(?<=[。！？!?；;])", para):
                sent = sent.strip()
                if not sent:
                    continue
                if len(buf) + len(sent) > max_chars and buf:
                    pieces.append(buf.strip())
                    buf = sent
                else:
                    buf = (buf + sent).strip()
        else:
            if len(buf) + len(para) + 1 > max_chars and buf:
                pieces.append(buf.strip())
                buf = para
            else:
                buf = (buf + "\n" + para).strip()
    if buf:
        pieces.append(buf.strip())
    return [p for p in pieces if p]


def split_chunks(text, max_chars=6000):
    """优先按章节标题切分；切不动或章节过长则按固定字数二次切分。
    返回 [{index,heading,char_start,char_end,text}]。"""
    matches = list(HEADING_RE.finditer(text))
    raw = []
    if len(matches) >= 2:
        bounds = [m.start() for m in matches] + [len(text)]
        for i in range(len(bounds) - 1):
            seg = text[bounds[i]:bounds[i + 1]].strip()
            heading = matches[i].group(1).strip()
            # 标题若与正文粘在同一行，把标题从正文里剥出来
            first_nl = seg.find("\n")
            if first_nl != -1 and seg[:first_nl].strip() == heading:
                seg = seg[first_nl:].strip()
            # 剥完若只剩标题本身或为空，跳过（避免纯标题块）
            if seg and seg != heading:
                raw.append((heading, bounds[i], seg))
    else:
        for i in range(0, len(text), max_chars):
            seg = text[i:i + max_chars].strip()
            if seg:
                raw.append((f"片段 {len(raw)+1}", i, seg))

    chunks = []
    for heading, start, seg in raw:
        for piece in _split_long(seg, max_chars):
            chunks.append({
                "index": len(chunks),
                "heading": heading,
                "char_start": start,
                "char_end": start + len(seg),
                "text": piece,
            })
    return chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--url")
    ap.add_argument("--chunks", action="store_true")
    ap.add_argument("--max-chars", type=int, default=6000)
    args = ap.parse_args()

    if args.url:
        title, text = fetch_url(args.url)
    elif args.path:
        title = os.path.basename(args.path)
        text = read_text(args.path)
    else:
        raise SystemExit("请提供文件路径或 --url，或直接粘贴文本给模型分析。")

    text = ensure_text(text, "文件" if args.path else "网页")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if args.chunks:
        out = {
            "title": title,
            "total_chars": len(text),
            "chunk_count": None,
            "chunks": split_chunks(text, args.max_chars),
        }
        out["chunk_count"] = len(out["chunks"])
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"# {title}\n\n{text}")


if __name__ == "__main__":
    main()
