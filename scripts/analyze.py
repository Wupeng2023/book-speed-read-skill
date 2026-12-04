#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analyze.py — book-speed-read 串联入口。

职责：取文本（文件/链接/书名）→ 切块 → 调用模型按模板产出 JSON → 校验 → 渲染 HTML。

三种模型接入方式：
  方式 A（宿主 Agent 直接产出，默认）：Agent 自己读文本/分块文件，按模板生成 result.json，
      再执行 python analyze.py --json result.json --genre fiction -o report.html
  方式 B（内置 OpenAI 兼容客户端）：--base-url/--api-key/--model 直连任意 OpenAI 兼容接口；
      密钥优先读环境变量 BOOK_BASE_URL / BOOK_API_KEY / BOOK_MODEL。
  方式 C（外接命令）：--model-cmd 指定 stdin 收文本、stdout 出 JSON 的命令。

长文本（超过 --max-chars）默认走 map-reduce：分块提取事实 → 汇总成一份报告。
方式 A 无法直连模型时，会把分块文件写到 --chunks-dir，交由宿主 Agent 逐块分析后合并。

用法（Windows 用 python，Linux/macOS 用 python3）：
  python analyze.py book.txt --genre fiction -o report.html
  python analyze.py --url https://... --genre nonfiction -o report.html
  python analyze.py --json result.json --genre fiction -o report.html
  python analyze.py --title "活着" --genre fiction -o report.html
  python analyze.py --demo honglou -o report.html
"""
import argparse, json, re, subprocess, sys
import urllib.request, urllib.error
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract as ex  # noqa: E402
import render_html as rh  # noqa: E402

def _examples_dir():
    """示例目录：Skill 内是 assets/examples/，克隆仓库直接跑时是 examples/，两处都认。"""
    for cand in (os.path.join(HERE, "..", "assets", "examples"),
                 os.path.join(HERE, "..", "examples")):
        if os.path.isdir(cand):
            return cand
    return os.path.join(HERE, "..", "assets", "examples")


EXAMPLES = _examples_dir()
DEMOS = ["honglou", "littleprince", "sapiens", "robotvac", "qinshihuang"]
GENRES = ["fiction", "nonfiction", "business", "history"]
HELPER_KEYS = {"title", "genre", "core_name", "kpi", "tags"}


def load_template(genre):
    p = os.path.join(HERE, "..", "templates", f"{genre}.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def build_prompt(template, text, title=None):
    """把模板 system_prompt + schema + 文本拼成给模型的输入。
    title 非空时为「书名直出」模式：无原文，凭通识产出，冷门/不确定处须标注。"""
    schema = "\n\n输出 schema：\n" + json.dumps(template["schema"], ensure_ascii=False, indent=2)
    if title:
        return (template["system_prompt"]
                + "\n\n【书名直出模式】用户只给了书名，没有提供原文。请你依据自己已有的"
                  "关于《" + title + "》的通识知识，严格按下面 schema 产出速读报告。"
                  "经典名著/畅销书可直接写；对自己不确定的细节、冷门或小众作品，"
                  "在对应字段末尾标注“（基于通识，建议核对）”，不要编造具体回目、数字或原文引文。"
                + schema
                + "\n\n书名：《" + title + "》")
    return (template["system_prompt"]
            + schema
            + "\n\n原文如下：\n" + text)


MAP_SCHEMA_HINT = """{
  "chunk_index": 整数,
  "summary": "本块 60 字内概述",
  "outline": ["本块的关键情节/章节要点，一条一句"],
  "characters": [{"name": "人物名", "role": "身份", "note": "本块中关于他的关键信息"}],
  "timeline": [{"when": "章节或时间", "event": "发生了什么"}],
  "themes": ["本块体现的主题/观点"],
  "quotes": [{"text": "原文原句", "chapter": "出处"}],
  "data_points": ["本块出现的数字或结论（商业/历史/非虚构类）"]
}"""


def build_map_prompt(template, chunk, idx, total, title):
    return (f"你在为《{title}》做速读报告，现在只分析第 {idx}/{total} 块原文。"
            "不要写全书评价，只抽取本块中确实出现的事实，输出紧凑 JSON（不要代码块、不要解释文字），结构：\n"
            + MAP_SCHEMA_HINT
            + "\n没有的字段给空数组；不得编造，不得引用本块之外的内容。\n\n本块原文：\n"
            + chunk["text"])


def build_reduce_prompt(template, partials, title, max_chars=24000):
    schema = "\n\n输出 schema：\n" + json.dumps(template["schema"], ensure_ascii=False, indent=2)
    merged = json.dumps(partials, ensure_ascii=False, separators=(",", ":"))
    if len(merged) > max_chars:
        # 超长时压缩每条文本，保留覆盖面
        slim = []
        for p in partials:
            slim.append({
                "summary": str(p.get("summary", ""))[:80],
                "outline": [str(x)[:60] for x in p.get("outline", [])][:8],
                "characters": [{"name": c.get("name", ""), "role": str(c.get("role", ""))[:20],
                                "note": str(c.get("note", ""))[:40]}
                               for c in p.get("characters", [])][:10],
                "timeline": [{"when": str(t.get("when", ""))[:20], "event": str(t.get("event", ""))[:60]}
                             for t in p.get("timeline", [])][:10],
                "themes": [str(x)[:40] for x in p.get("themes", [])][:6],
                "quotes": [{"text": str(q.get("text", ""))[:60], "chapter": str(q.get("chapter", ""))[:20]}
                           for q in p.get("quotes", [])][:6],
                "data_points": [str(x)[:60] for x in p.get("data_points", [])][:8],
            })
        merged = json.dumps(slim, ensure_ascii=False, separators=(",", ":"))
    return (template["system_prompt"]
            + "\n\n【汇总阶段】下面是同一本书分块提取的多份事实清单，请把它们合并成一份完整速读报告："
              "去重同一人物/同一事件的不同称呼，按章节或时间先后排列，冲突处以更具体、更靠后的原文为准；"
              "只保留有依据的内容，不得因为汇总而新增原文之外的事实。严格按下面 schema 输出 JSON。"
            + schema
            + "\n\n分块提取结果：\n" + merged
            + f"\n\n书名：《{title}》")


def extract_json(text):
    """容错解析模型输出：剥离代码块、截取最外层大括号、容忍多余前后缀。"""
    raw = (text or "").strip()
    raw = re.sub(r"^\s*```[a-zA-Z]*\s*", "", raw)
    raw = re.sub(r"\s*```\s*$", "", raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    start = raw.find("{")
    if start < 0:
        raise SystemExit("模型返回内容里找不到 JSON：\n" + raw[:300])
    depth, in_str, esc = 0, False, False
    for i in range(start, len(raw)):
        ch = raw[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(raw[start:i + 1])
                    except json.JSONDecodeError:
                        break
    raise SystemExit("模型返回的不是合法 JSON（可能被截断，可加大 --max-tokens 或调小 --max-chars）：\n"
                     + raw[:300])


def call_openai_compat(prompt, base_url, api_key, model, temperature=0.3,
                       timeout=600, max_tokens=None, json_mode=True):
    """标准库调 OpenAI 兼容 /chat/completions。不支持 response_format 的接口自动降级重试。"""
    base = base_url.rstrip("/")
    if not re.search(r"/v\d+(/chat/completions)?$", base):
        base = base + "/v1"
    url = base + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system",
             "content": "你是书籍/长文速读分析器，严格按给定 schema 输出 JSON，不要输出 schema 之外的文字。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
    }
    if max_tokens:
        payload["max_tokens"] = max_tokens
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    def post(body):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        if api_key:
            req.add_header("Authorization", f"Bearer {api_key}")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    try:
        body = post(payload)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:300]
        # 部分厂商不支持 response_format / max_tokens，降级重试一次
        if e.code in (400, 422) and json_mode:
            fallback = dict(payload)
            fallback.pop("response_format", None)
            print(f"[提示] 接口不支持 response_format（HTTP {e.code}），已去掉该参数重试。", file=sys.stderr)
            try:
                body = post(fallback)
            except urllib.error.HTTPError as e2:
                raise SystemExit(f"API 调用失败 HTTP {e2.code}：{e2.read().decode('utf-8', 'ignore')[:300]}")
        else:
            raise SystemExit(f"API 调用失败 HTTP {e.code}：{detail}")
    except urllib.error.URLError as e:
        raise SystemExit(f"API 连接失败：{e.reason}")

    choice = body["choices"][0]
    content = choice["message"]["content"]
    if choice.get("finish_reason") == "length":
        raise SystemExit("模型输出被 max_tokens 截断：请调大 --max-tokens，或调小 --max-chars 让每块更短。")
    return extract_json(content)


def call_model(prompt, args):
    """按方式 B / C 调用模型并返回解析后的 dict。"""
    if args.model_cmd:
        proc = subprocess.run(args.model_cmd, input=prompt, shell=True,
                              capture_output=True, text=True, timeout=600)
        if proc.returncode != 0:
            raise SystemExit(f"模型调用失败：{proc.stderr[:500]}")
        return extract_json(proc.stdout)
    return call_openai_compat(prompt, args.base_url, args.api_key, args.model,
                              max_tokens=args.max_tokens)


def has_backend(args):
    return bool(args.model_cmd or (args.base_url and args.model))


def validate_data(data, template, strict=False):
    """对照模板 schema 检查字段名：拼错的键会被渲染层静默忽略，这里提前暴露。"""
    if not template:
        print("[校验] 未提供 --genre，跳过字段校验。", file=sys.stderr)
        return []
    schema = template.get("schema", {})
    known = set(schema)
    got = set(data)
    missing = [k for k in known if k not in got and "可选" not in str(schema[k])]
    unknown = [k for k in got if k not in known and k not in HELPER_KEYS]
    msgs = []
    if missing:
        msgs.append(f"[校验] 缺少字段 {missing}（渲染时会整块隐藏）")
    if unknown:
        msgs.append(f"[校验] 多余/疑似拼错的字段 {unknown}（渲染时会忽略，请核对模板）")
    if msgs:
        for m in msgs:
            print(m, file=sys.stderr)
        for k in missing[:5]:
            print(f"   · {k}：{schema.get(k)}", file=sys.stderr)
    else:
        print("[校验] 字段齐全，与模板一致。", file=sys.stderr)
    if strict and msgs:
        raise SystemExit("字段校验未通过（--strict）：请修正 result.json 后重试。")
    return msgs


def dump_chunks(chunks, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for c in chunks:
        safe = re.sub(r"[^\w\u4e00-\u9fa5]+", "_", str(c.get("heading", ""))).strip("_")[:30]
        name = f"{c['index'] + 1:02d}_{safe or 'chunk'}.txt"
        p = os.path.join(out_dir, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(f"# {c.get('heading', '')}\n\n{c['text']}")
        paths.append(p)
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--url")
    ap.add_argument("--genre", choices=GENRES)
    ap.add_argument("--json", help="直接使用已有的模型结果 JSON，跳过取文本与模型调用")
    ap.add_argument("--title", help="只给书名/文章名：不抓全文，凭通识按模板直出 JSON")
    ap.add_argument("--model-cmd", help="方式C：外接模型命令，stdin 收文本，stdout 出 JSON")
    ap.add_argument("--base-url", default=os.environ.get("BOOK_BASE_URL"),
                    help="方式B：OpenAI 兼容接口 base url（也可用环境变量 BOOK_BASE_URL）")
    ap.add_argument("--api-key", default=os.environ.get("BOOK_API_KEY"),
                    help="方式B：API 密钥（也可用环境变量 BOOK_API_KEY，勿写进脚本）")
    ap.add_argument("--model", default=os.environ.get("BOOK_MODEL"),
                    help="方式B：模型名（也可用环境变量 BOOK_MODEL）")
    ap.add_argument("--max-tokens", type=int, default=None, help="方式B：单次输出上限，长 schema 建议 4096+")
    ap.add_argument("--demo", choices=DEMOS)
    ap.add_argument("-o", "--out")
    ap.add_argument("--max-chars", type=int, default=6000,
                    help="单块最大字符数；原文超过该值自动走分块+汇总（默认 6000）")
    ap.add_argument("--no-chunk", action="store_true", help="强制整篇一次分析（短文本或自建模型时可用）")
    ap.add_argument("--chunks-dir", help="方式A 下分块文件的输出目录（默认 ./chunks-<书名>）")
    ap.add_argument("--validate", action="store_true", help="渲染前按模板检查字段（默认已开启提示）")
    ap.add_argument("--strict", action="store_true", help="字段校验不通过时直接失败")
    args = ap.parse_args()

    # 1) 载入结果 JSON 或内置示例（位置参数直接给 .json 时按结果文件处理）
    if not args.json and args.path and args.path.lower().endswith(".json"):
        args.json, args.path = args.path, None
    template = None
    data = None
    if args.json:
        with open(args.json, encoding="utf-8") as f:
            data = json.load(f)
        if args.genre:
            template = load_template(args.genre)
        elif data.get("genre") in GENRES:
            template = load_template(data["genre"])
    elif args.demo:
        p = os.path.join(EXAMPLES, f"{args.demo}.json")
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        if data.get("genre") in GENRES:
            template = load_template(data["genre"])
    else:
        # 2) 取文本（书名直出模式无需取原文）
        if args.title:
            title, text = args.title, ""
        elif args.url:
            title, text = ex.fetch_url(args.url)
        elif args.path:
            title = os.path.splitext(os.path.basename(args.path))[0]
            text = ex.read_text(args.path)
        else:
            raise SystemExit("请提供文件路径、--url、--title、--json 或 --demo")
        if not args.genre:
            raise SystemExit("请用 --genre 指定体裁（fiction/nonfiction/business/history）")
        template = load_template(args.genre)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        chunks = [] if args.title or args.no_chunk else ex.split_chunks(text, args.max_chars)
        long_text = len(chunks) > 1

        if long_text and has_backend(args):
            # map-reduce：逐块提取 → 汇总成报告
            partials = []
            for c in chunks:
                print(f"[分块 {c['index'] + 1}/{len(chunks)}] {c.get('heading', '')}", file=sys.stderr)
                partials.append(call_model(build_map_prompt(template, c, c["index"] + 1, len(chunks), title), args))
            print(f"[汇总] 合并 {len(partials)} 块结果", file=sys.stderr)
            data = call_model(build_reduce_prompt(template, partials, title), args)
        elif long_text and not has_backend(args):
            # 方式 A：把分块落盘，交宿主 Agent 逐块分析
            out_dir = args.chunks_dir or os.path.join(".", f"chunks-{re.sub(r'[^\w\u4e00-\u9fa5]+', '_', title)[:20]}")
            paths = dump_chunks(chunks, out_dir)
            print(f"原文共 {len(text)} 字，已切成 {len(paths)} 块，写入 {out_dir}", file=sys.stderr)
            for p in paths:
                print("  " + p, file=sys.stderr)
            raise SystemExit("篇幅较长，请逐块按模板提取事实后合并成 result.json，"
                             "再用 --json result.json --genre <体裁> -o report.html 渲染；"
                             "或配置方式B（--base-url/--api-key/--model）让脚本自动分块汇总。")
        else:
            prompt = build_prompt(template, text, title=args.title)
            if not has_backend(args):
                print("=== 把以下提示词交给模型，把返回的 JSON 存盘后用 --json 传入 ===", file=sys.stderr)
                print(prompt, file=sys.stderr)
                raise SystemExit("未提供 --base-url/--model（方式B）、--model-cmd（方式C）或 --json。")
            data = call_model(prompt, args)

    # 3) 校验字段 → 渲染
    validate_data(data, template, strict=args.strict)
    html_out = rh.build(data)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(html_out)
        print(f"已写出 {args.out}")
    else:
        sys.stdout.write(html_out)


if __name__ == "__main__":
    main()
