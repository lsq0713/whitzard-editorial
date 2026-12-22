#!/usr/bin/env python3
"""从微信公众号原文 HTML 提取真实 UI 样式样本并归档到 corpus/_ui-archive/。

微信原文的正文容器 <div id="js_content"> 保留公众号后台编辑器的全部 inline CSS，
是白泽历史 UI 样式（配色、字号、圆角、间距、组件结构）的唯一可核实来源。

用法：
    # 从 URL 列表采集（每行一个 mp.weixin.qq.com/s?... 链接）
    python3 extract_wx_ui.py --urls urls.txt --out corpus/_ui-archive

    # 从已保存的原始 HTML 采集
    python3 extract_wx_ui.py --html /tmp/wx_raw/00.html --out corpus/_ui-archive

    # 同时更新 tokens.json 汇总
    python3 extract_wx_ui.py --urls urls.txt --out corpus/_ui-archive --summary
"""

import argparse
import concurrent.futures
import datetime
import html as htmllib
import json
import os
import re
import sys
import urllib.request
from collections import Counter
from html.parser import HTMLParser

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


class JsContentExtractor(HTMLParser):
    """按标签深度精确摘出 <div id="js_content"> 的完整内部 HTML。"""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.depth = 0
        self.started = False
        self.done = False
        self.buf = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if self.done:
            return
        if not self.started:
            if tag == "div" and d.get("id") == "js_content":
                self.started = True
                self.depth = 1
            return
        # 微信正文结束后的工具区/推荐区：正文 inner div 可能未严格闭合，以此截断
        if d.get("id") == "js_temp_bottom_area" or "rich_media_area_extra" in d.get("class", ""):
            self.started = False
            self.done = True
            return
        self.depth += 1
        self.buf.append(self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        if self.started and not self.done:
            self.buf.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if not self.started or self.done:
            return
        if tag == "div":
            self.depth -= 1
            if self.depth == 0:
                self.started = False
                return
        self.buf.append("</%s>" % tag)

    def handle_data(self, data):
        if self.started and not self.done:
            self.buf.append(data)

    def handle_entityref(self, name):
        if self.started and not self.done:
            self.buf.append("&%s;" % name)

    def handle_charref(self, name):
        if self.started and not self.done:
            self.buf.append("&#%s;" % name)

    def handle_comment(self, data):
        if self.started and not self.done:
            self.buf.append("<!--%s-->" % data)

    @property
    def content(self):
        return "".join(self.buf)


def normalize_color(c):
    """把 rgb/rgba/#hex 统一成便于统计的字符串（保留 rgba alpha）。"""
    c = c.strip().lower()
    m = re.fullmatch(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", c)
    if m:
        return "#%02x%02x%02x" % tuple(int(x) for x in m.groups())
    m = re.fullmatch(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([\d.]+)\s*\)", c)
    if m:
        return "#%02x%02x%02x@%s" % (int(m[1]), int(m[2]), int(m[3]), m[4])
    if re.fullmatch(r"#[0-9a-f]{3}", c):
        return "#" + "".join(ch * 2 for ch in c[1:])
    if re.fullmatch(r"#[0-9a-f]{6}", c):
        return c
    return ""


def extract_tokens(body_html):
    """统计正文 inline style 中的高频视觉令牌。"""
    styles = re.findall(r'style="([^"]*)"', body_html)
    colors = Counter()
    sizes = Counter()
    radii = Counter()
    line_heights = Counter()
    letter_spacings = Counter()
    max_widths = Counter()
    border_lefts = Counter()
    for s in styles:
        for c in re.findall(r"(?:background(?:-color)?|color|border(?:-[a-z]+)?)\s*:\s*(#[0-9a-fA-F]{3,6}|rgba?\([^)]*\))", s):
            nc = normalize_color(c)
            if nc and not nc.startswith("#ffffff"):
                colors[nc] += 1
        for k, bucket in [
            (r"font-size\s*:\s*([\d.]+px)", sizes),
            (r"border-radius\s*:\s*([^;]+)", radii),
            (r"line-height\s*:\s*([^;]+)", line_heights),
            (r"letter-spacing\s*:\s*([^;]+)", letter_spacings),
            (r"max-width\s*:\s*([^;]+)", max_widths),
            (r"border-left\s*:\s*([^;]+)", border_lefts),
        ]:
            for v in re.findall(k, s):
                bucket[v.strip()] += 1
    def top(counter, n=12):
        return [{"value": k, "count": v} for k, v in counter.most_common(n)]
    return {
        "inline_style_blocks": len(styles),
        "colors": top(colors, 16),
        "font_sizes": top(sizes, 10),
        "border_radii": top(radii, 10),
        "line_heights": top(line_heights, 8),
        "letter_spacings": top(letter_spacings, 6),
        "max_widths": top(max_widths, 6),
        "border_lefts": top(border_lefts, 6),
        "signals": {
            "images": len(re.findall(r"<img\b", body_html)),
            "tables": len(re.findall(r"<table\b", body_html)),
            "flex_blocks": len(re.findall(r"display\s*:\s*flex", body_html)),
            "section_blocks": len(re.findall(r"<section\b", body_html)),
        },
    }


def clean_body(body_html):
    """把微信正文清洗成可独立渲染的 HTML 片段：图片 data-src 转 src，去掉脚本与隐藏属性。"""
    s = body_html
    s = re.sub(r"<script[\s\S]*?</script>", "", s)
    s = s.replace('style="visibility: hidden; opacity: 0; "', "")
    # data-src 是原图，优先级高于缩略图 data-cropdst
    s = re.sub(r'\sdata-src="([^"]+)"', lambda m: ' src="%s" data-src="%s"' % (m[1], m[1]), s)
    s = re.sub(r'\sdata-cropdst="[^"]+"', "", s)
    return s.strip()


def slugify(title, maxlen=36):
    s = re.sub(r"[\\/:*?\"<>|\s]+", "", title)
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff\-_（）()\[\]【】·]+", "", s)
    return s[:maxlen] or "untitled"


def parse_meta(raw):
    def meta(prop):
        m = re.search(r'<meta property="%s" content="([^"]*)"' % prop, raw)
        return htmllib.unescape(m.group(1)) if m else ""
    m = re.search(r'var create_time\s*=\s*"?(\d{10})', raw) or re.search(r'"create_time"\s*:\s*"?(\d{10})', raw)
    ts = int(m.group(1)) if m else None
    date = datetime.datetime.fromtimestamp(ts, datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d") if ts else "unknown"
    link = re.search(r'var msg_link\s*=\s*"([^"]+)"', raw)
    canonical_url = htmllib.unescape(link.group(1)) if link else ""
    biz = re.search(r'__biz=([^&"\' ]+)', canonical_url)
    mid = re.search(r'\bmid=(\d+)', canonical_url)
    return {
        "title": meta("og:title"),
        "digest": meta("og:description"),
        "date": date,
        "biz": biz.group(1) if biz else "",
        "mid": mid.group(1) if mid else "",
        "url": canonical_url,
        "source": "微信公众号原文（inline CSS 实测）",
    }


def process(url=None, raw=None, out_dir=None, overwrite=False):
    if raw is None:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    meta = parse_meta(raw)
    if not meta["title"] or meta["title"] == "?":
        return None
    p = JsContentExtractor()
    p.feed(raw)
    body = p.content
    if len(body) < 300:
        return None
    meta["url"] = url or meta.get("url", "")
    meta["body_chars"] = len(body)
    meta["tokens"] = extract_tokens(body)
    year = meta["date"][:4] if meta["date"] != "unknown" else "unknown"
    fname = "%s_%s_wx.html" % (meta["date"], slugify(meta["title"]))
    dest_dir = os.path.join(out_dir, year)
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, fname)
    if overwrite or not os.path.exists(dest):
        header = (
            "<!--\n"
            "title: %s\ndate: %s\nurl: %s\n"
            "source: 微信公众号原文 js_content DOM（inline CSS 原样保留，图片 data-src→src）\n"
            "-->\n" % (meta["title"], meta["date"], meta["url"])
        )
        with open(dest, "w", encoding="utf-8") as f:
            f.write(header + clean_body(body) + "\n")
    meta["file"] = os.path.relpath(dest, out_dir)
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--urls", help="URL 列表文件，每行一个微信原文链接")
    ap.add_argument("--html", nargs="*", help="已保存的原始 HTML 文件")
    ap.add_argument("--out", default="corpus/_ui-archive")
    ap.add_argument("--summary", action="store_true", help="聚合输出 tokens.json")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    items = []
    if args.urls:
        items += [l.strip() for l in open(args.urls, encoding="utf-8") if l.strip().startswith("http")]
    if args.html:
        items += args.html

    def run(it):
        try:
            if it.startswith("http"):
                return process(url=it, out_dir=args.out, overwrite=args.overwrite)
            return process(raw=open(it, encoding="utf-8", errors="ignore").read(), out_dir=args.out, overwrite=args.overwrite)
        except Exception as e:
            print("SKIP %s: %s" % (it[:80], e), file=sys.stderr)
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        results = [r for r in ex.map(run, items) if r]
    results.sort(key=lambda x: x["date"])
    for r in results:
        print("%s  %-55s  style=%d  colors=%d" % (r["date"], r["title"][:50], r["tokens"]["inline_style_blocks"], len(r["tokens"]["colors"])))
    if args.summary:
        with open(os.path.join(args.out, "tokens.json"), "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print("WROTE", os.path.join(args.out, "tokens.json"), len(results), "samples")


if __name__ == "__main__":
    main()
