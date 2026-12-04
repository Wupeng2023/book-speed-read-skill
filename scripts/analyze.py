#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analyze.py — book-speed-read 串联入口。

职责：取文本（文件/链接/粘贴）→ 切块 → 调用模型按模板产出 JSON → 渲染 HTML。

模型调用说明（重要）：本 Skill 不内置任何厂商密钥，提供三种接入方式：

方式 A（宿主 Agent 直接产出，默认）：
  Agent 自己读 extract.py 切出的文本，按对应模板生成 result.json，再执行：
      python analyze.py --json result.json -o report.html

方式 B（内置 OpenAI 兼容客户端，他人自接 API）：
  用 --base-url / --api-key / --model 直连任意 OpenAI 兼容接口
  （DeepSeek、通义、智谱、OpenAI、Moonshot 等），密钥优先读环境变量：
      python analyze.py book.pdf --genre fiction \
          --base-url https://api.deepseek.com --model deepseek-chat \
          --api-key $DEEPSEEK_API_KEY -o report.html
  也可用环境变量 BOOK_BASE_URL / BOOK_API_KEY / BOOK_MODEL 代替参数。

方式 C（外接命令，高级自定义）：
  用 --model-cmd 指定一个接收切块文本、打印 JSON 的命令：
      python analyze.py book.pdf --genre fiction --model-cmd "./call_llm.sh" -o report.html
  --model-cmd 收到 stdin=切块合并文本，stdout 必须是符合模板的 JSON。

用法：
  python analyze.py book.txt --genre fiction -o report.html
  python analyze.py --url https://... --genre nonfiction -o report.html
  python analyze.py --json result.json -o report.html
  python analyze.py --demo honglou -o report.html
"""
import argparse, json, subprocess, sys, os, re
import urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract as ex  # noqa: E402
import render_html as rh  # noqa: E402


def load_template(genre):
    p = os.path.join(HERE, "..", "templates", f"{genre}.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def build_prompt(template, text, title=None):
    """把模板 system_prompt + schema + 文本拼成给模型的输入。
    title 非空时为“书名直出”模式：无原文，凭通识产出，冷门/不确定处须标注。"""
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


def call_openai_compat(prompt, base_url, api_key, model, temperature=0.3, timeout=600):
    """用标准库 urllib 调 OpenAI 兼容 /chat/completions，返回解析后的 JSON。
    base_url 可带或不带 /v1；自动补全到 /chat/completions。"""
    base = base_url.rstrip("/")
    if not re.search(r"/v\d+(/chat/completions)?$", base):
        base = base + "/v1"
    url = base + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你是书籍/长文速读分析器，严格按给定 schema 输出 JSON，不要输出 schema 之外的文字。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "response_format": {"type": "json_object"},
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:500]
        raise SystemExit(f"API 调用失败 HTTP {e.code}：{detail}")
    except urllib.error.URLError as e:
        raise SystemExit(f"API 连接失败：{e.reason}")
    text = body["choices"][0]["message"]["content"]
    # 容错：剥离 ```json 代码块包裹
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        text = m.group(0)
    return json.loads(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--url")
    ap.add_argument("--genre", choices=["fiction", "nonfiction", "business", "history"])
    ap.add_argument("--json", help="直接使用已有的模型结果 JSON，跳过取文本与模型调用")
    ap.add_argument("--title", help="只给书名/文章名：不抓全文，模型凭已有通识按模板直出 JSON（冷门书标注“基于通识、建议核对”）")
    ap.add_argument("--model-cmd", help="方式C：外接模型命令，stdin 收文本，stdout 出 JSON")
    ap.add_argument("--base-url", default=os.environ.get("BOOK_BASE_URL"),
                    help="方式B：OpenAI 兼容接口 base url（如 https://api.deepseek.com），也可用环境变量 BOOK_BASE_URL")
    ap.add_argument("--api-key", default=os.environ.get("BOOK_API_KEY"),
                    help="方式B：API 密钥，也可用环境变量 BOOK_API_KEY（勿硬写进脚本）")
    ap.add_argument("--model", default=os.environ.get("BOOK_MODEL"),
                    help="方式B：模型名（如 deepseek-chat / qwen-plus / gpt-4o-mini），也可用环境变量 BOOK_MODEL")
    ap.add_argument("--demo", choices=["honglou", "littleprince", "sapiens", "robotvac", "qinshihuang"])
    ap.add_argument("-o", "--out")
    ap.add_argument("--max-chars", type=int, default=6000)
    args = ap.parse_args()

    # 1) 直接给结果 JSON 或内置示例
    if args.json:
        with open(args.json, encoding="utf-8") as f:
            data = json.load(f)
    elif args.demo == "honglou":
        import importlib.util
        dp = os.path.join(HERE, "..", "examples", "honglou_result.py")
        spec = importlib.util.spec_from_file_location("hl", dp)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        data = m.DATA
    elif args.demo == "littleprince":
        with open(os.path.join(HERE, "..", "examples", "littleprince.json"), encoding="utf-8") as f:
            data = json.load(f)
    elif args.demo in ("sapiens", "robotvac", "qinshihuang"):
        with open(os.path.join(HERE, "..", "examples", f"{args.demo}.json"), encoding="utf-8") as f:
            data = json.load(f)
    else:
        # 2) 取文本（书名直出模式无需取原文）
        if args.title:
            title, text = args.title, ""
        elif args.url:
            title, text = ex.fetch_url(args.url)
        elif args.path:
            title = os.path.basename(args.path)
            text = ex.read_text(args.path)
        else:
            raise SystemExit("请提供文件路径、--url、--title、--json 或 --demo")
        if not args.genre:
            raise SystemExit("请用 --genre 指定体裁（fiction/nonfiction/business/history）")
        template = load_template(args.genre)
        prompt = build_prompt(template, text, title=args.title)

        # 3) 调模型：方式B 内置 OpenAI 兼容客户端；方式C 外接命令；方式A 由宿主 Agent 自行产出 JSON 后用 --json 传入
        if args.model_cmd:
            proc = subprocess.run(args.model_cmd, input=prompt, shell=True,
                                  capture_output=True, text=True, timeout=600)
            if proc.returncode != 0:
                raise SystemExit(f"模型调用失败：{proc.stderr}")
            data = json.loads(proc.stdout)
        elif args.base_url and args.model:
            # 方式B：内置 OpenAI 兼容客户端
            data = call_openai_compat(prompt, args.base_url, args.api_key, args.model)
        else:
            # 方式 A：把拼好的 prompt 打印出来，交给宿主 Agent 拿去调模型
            print("=== 把以下内容交给模型，将返回 JSON 存盘后用 --json 传入 ===", file=sys.stderr)
            print(prompt, file=sys.stderr)
            raise SystemExit("未提供 --base-url/--model（方式B）、--model-cmd（方式C）或 --json："
                             "可由宿主 Agent 按上述 prompt 产出 result.json 再用 --json 传入；"
                             "书名直出时无需抓原文，模型凭通识产出即可，"
                             "或用 --base-url/--api-key/--model 接外部 OpenAI 兼容接口。")

    html_out = rh.build(data)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(html_out)
        print(f"已写出 {args.out}")
    else:
        sys.stdout.write(html_out)


if __name__ == "__main__":
    main()
