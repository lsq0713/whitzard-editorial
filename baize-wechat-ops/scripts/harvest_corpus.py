#!/usr/bin/env python3
"""从微信原文及授权转载页批量采集白泽公众号推文，清洗后归档到 corpus/YYYY/。

用法：
    python3 harvest_corpus.py --urls urls.txt --out corpus
    python3 harvest_corpus.py --urls urls.txt --raw-dir /tmp/harvest_raw --out corpus --catalog

规则：
- 仅收录可核实为「复旦白泽战队」的推文（正文/标题含团队名或固定标语）。
- 剔除转载站附加内容：AI 文章总结、综合评分、分类、免责声明、版权声明、
  「在小说阅读器读本章」、广告词、OCR 噪声。
- 按标题去重，不覆盖已归档语料；自动判定栏目与发布日期（无日期标 unknown）。
- 微信原文链接可同时用 --ui-out 归档真实 inline CSS 样本。
"""

import argparse
import concurrent.futures
import html as htmllib
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_wx_ui import JsContentExtractor, process as process_wx

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

COLUMNS = [
    "成果分享", "研究分享", "白泽科普", "参会特辑", "首尔特辑", "活动回顾",
    "讲座预告", "课程分享", "人物访谈", "喜报", "录用速递", "白泽新闻",
    "白泽迎新", "年终总结", "白泽带你读论文", "白泽AI威胁情报", "求职成长记",
    "访谈资讯", "科创动态", "白泽成果分享",
]

# 转载站噪声：从「文章总结」到正文开始，以及文末固定声明块
NOISE_START = re.compile(r"^\s*文章总结：[\s\S]*?文章分类：[^\n]*\n")
NOISE_TAIL = re.compile(
    r"(免责声明[:：]|版权声明|本站仅做备份收录|本文转载自|【声明】内容源于网络|"
    r"在小说阅读器读本章|在公众号小说中沉浸阅读|选购行车记录仪|查阅电子地图|"
    r"组装电脑配件|深入探索|文章总结：|综合评分：|文章分类：|^\s*去阅读\s*$|"
    r"^\s*原创\s*$|^\s*上海\s*$|^\s*复旦白泽战队\s*$|^\s*在有情怀的安全团队\s*$|"
    r"^\s*一个有情怀的安全团队\s*$|^\s*20\d{2}年\d{1,2}月\d{1,2}日\s+\d{2}:\d{2}\s*$)"
)


def norm_title(s):
    """标准化标题用于去重：统一竖线、空格、引号与标点。"""
    s = s.replace("｜", "|").replace(" ", "")
    s = re.sub(r"[“”\"'’‘]", "", s)
    s = re.sub(r"[|｜\-—:：,，、!！?？]+", "|", s)
    return re.sub(r"\|+", "|", s).strip("|")


def clean_text(fragment):
    """把 HTML 片段转为干净的 Markdown-ish 文本，保留章节与图注行。"""
    s = fragment
    s = re.sub(r"<script[\s\S]*?</script>", "", s)
    s = re.sub(r"<style[\s\S]*?</style>", "", s)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</(p|div|section|h[1-6]|li|tr)>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmllib.unescape(s)
    s = s.replace("\xa0", " ").replace("\u3000", " ")
    lines = []
    for raw in s.splitlines():
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if not line or NOISE_TAIL.search(line):
            continue
        lines.append(line)
    text = "\n".join(lines)
    text = NOISE_START.sub("", text)
    return text.strip()


def title_from_html(raw):
    m = re.search(r"<title>(.*?)</title>", raw, re.S)
    t = htmllib.unescape(m.group(1)).strip() if m else ""
    t = re.sub(r"\s*[|｜\-—]\s*(ZONE\.CI 全球网|CN-SEC 中文网|FreeBuf|大数跨境)\s*$", "", t)
    t = re.sub(r"\s*[-_]\s*(CN-SEC|FreeBuf|大数跨境).*$", "", t)
    return t.strip(' "\r\n')


def body_from_html(raw, url):
    if "mp.weixin.qq.com" in url:
        p = JsContentExtractor()
        p.feed(raw)
        return clean_text(p.content)
    # ZONE.CI 系列（含 xyz./security. 子域）
    m = re.search(r'<div class="single-content"[^>]*>([\s\S]*?)<div class="turn-small"', raw)
    if m:
        return clean_text(m.group(1))
    # cn-sec / 通用
    for pat in [r'<div class="entry-content"[^>]*>([\s\S]*?)</div>\s*<footer',
                r'<div class="article-content"[^>]*>([\s\S]*?)</div>',
                r'<article[^>]*>([\s\S]*?)</article>']:
        m = re.search(pat, raw)
        if m:
            return clean_text(m.group(1))
    return ""


def guess_column(title):
    for c in COLUMNS:
        if title.startswith(c) or ("｜" + c) in title or ("|" + c) in title or c in title[:24]:
            return c
    return "其他"


def guess_date(text, raw, url):
    m = re.search(r"(20\d{2})年(\d{1,2})月(\d{1,2})日", text[:1000])
    if m:
        return "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))
    m = re.search(r'"datePublished"\s*:\s*"(20\d{2}-\d{2}-\d{2})', raw)
    if m:
        return m.group(1)
    m = re.search(r'var create_time\s*=\s*"?(\d{10})', raw)
    if m:
        import datetime
        return datetime.datetime.fromtimestamp(
            int(m.group(1)), datetime.timezone(datetime.timedelta(hours=8))
        ).strftime("%Y-%m-%d")
    m = re.search(r"/(20\d{2})-(\d{2})-(\d{2})", url)
    if m:
        return "%s-%s-%s" % m.groups()
    return "unknown"


def slugify(title, maxlen=34):
    s = re.sub(r"[\\/:*?\"<>|\s]+", "", title)
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff\-_（）()\[\]【】·]+", "", s)
    return s[:maxlen] or "untitled"


def is_baize(title, text, raw):
    blob = title + text[:2000] + raw[:4000]
    return ("复旦白泽战队" in blob or "一个有情怀的安全团队" in blob
            or "白泽战队" in title or "白泽" in title)


def fetch_one(item):
    i, url = item
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
        raw = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
        return i, url, raw, True
    except Exception:
        return i, url, "", False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--urls", required=True, help="URL 列表文件，每行一个")
    ap.add_argument("--raw-dir", help="已下载的原始 HTML 目录（文件名 00.html, 01.html ...）")
    ap.add_argument("--out", default="corpus")
    ap.add_argument("--ui-out", help="若为微信原文，同时把 UI 样式样本归档到该目录")
    ap.add_argument("--catalog", action="store_true", help="生成 corpus/CATALOG.md 全量目录")
    args = ap.parse_args()

    if args.urls.endswith(".json"):
        urls = json.load(open(args.urls, encoding="utf-8"))
    else:
        urls = [l.strip() for l in open(args.urls, encoding="utf-8") if l.strip().startswith("http")]
    os.makedirs(args.out, exist_ok=True)

    # 已归档标题集合，避免重复
    existing_titles = set()
    for root, _, files in os.walk(args.out):
        for fn in files:
            if not fn.endswith(".md") or fn in ("INDEX.md", "CATALOG.md"):
                continue
            with open(os.path.join(root, fn), encoding="utf-8", errors="ignore") as f:
                head = f.read(700)
            m = re.search(r"^title:\s*(.+)$", head, re.M)
            if m:
                existing_titles.add(norm_title(m.group(1).strip().strip('"')))

    items = list(enumerate(urls))
    if args.raw_dir:
        fetched = []
        for i, u in items:
            p = os.path.join(args.raw_dir, "%02d.html" % i)
            if os.path.exists(p):
                fetched.append((i, u, open(p, encoding="utf-8", errors="ignore").read(), True))
            else:
                fetched.append((i, u, "", False))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            fetched = list(ex.map(fetch_one, items))

    written, skipped, ui_done = [], 0, 0
    for i, url, raw, ok in fetched:
        if not ok or not raw:
            skipped += 1
            continue
        title = title_from_html(raw)
        text = body_from_html(raw, url)
        if not title or len(text) < 120 or not is_baize(title, text, raw):
            skipped += 1
            continue
        if norm_title(title) in existing_titles:
            skipped += 1
            continue
        existing_titles.add(norm_title(title))
        date = guess_date(text, raw, url)
        column = guess_column(title)
        year = date[:4] if date != "unknown" else "unknown"
        dest_dir = os.path.join(args.out, year)
        os.makedirs(dest_dir, exist_ok=True)
        fname = "%s_%s_%s.md" % (date, column, slugify(title))
        dest = os.path.join(dest_dir, fname)
        completeness = "full" if len(text) >= 1200 else "excerpt"
        meta = (
            "---\n"
            'title: "%s"\n'
            "date: %s\n"
            "column: %s\n"
            "completeness: %s\n"
            "source: %s\n"
            "source_url: %s\n"
            "---\n\n"
            "# %s\n\n"
            "%s\n"
            "\n**体例要点**：待补充（本稿由 harvest_corpus.py 自动清洗归档，转载站附加声明与广告已剔除）。\n"
        ) % (title.replace('"', "'"), date, column, completeness,
             "微信公众号原文" if "mp.weixin.qq.com" in url else "授权转载站备份",
             url, title, text)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(meta)
        written.append((date, column, title, completeness, os.path.relpath(dest, args.out), url))

        if args.ui_out and "mp.weixin.qq.com" in url:
            r = process_wx(url=url, out_dir=args.ui_out, overwrite=True)
            if r:
                ui_done += 1

    print("WRITTEN", len(written), "SKIPPED", skipped, "UI_SAMPLES", ui_done)
    for w in written:
        print(" ", w[0], w[1], "|", w[2][:60])

    if args.catalog:
        rows = []
        for root, _, files in os.walk(args.out):
            for fn in sorted(files):
                if not fn.endswith(".md") or fn in ("INDEX.md", "CATALOG.md"):
                    continue
                p = os.path.join(root, fn)
                head = open(p, encoding="utf-8", errors="ignore").read(800)
                def field(k):
                    m = re.search(r"^%s:\s*(.+)$" % k, head, re.M)
                    return m.group(1).strip().strip('"') if m else ""
                rel = os.path.relpath(p, args.out)
                rows.append((field("date"), field("column"), field("title") or fn,
                             field("completeness"), field("source_url"), rel))
        rows.sort(key=lambda x: x[0], reverse=True)
        lines = [
            "# 白泽公众号历史文章总目录",
            "",
            "由 `scripts/harvest_corpus.py` 汇总，覆盖微信原文、实验室官网与授权转载站可核实推文；",
            "每条标注完整度（`full` 全文 / `excerpt` 关键章节 / `summary` 仅摘要）。",
            "历史 UI 样式（inline CSS）另见 [`_ui-archive/INDEX.md`](_ui-archive/INDEX.md)。",
            "",
            "共 %d 篇：\n" % len(rows),
            "| 日期 | 栏目 | 标题 | 完整度 | 本地语料 | 来源 |",
            "|---|---|---|---|---|---|",
        ]
        for d, c, t, comp, url, rel in rows:
            lines.append("| %s | %s | %s | %s | [%s](%s) | %s |" % (
                d, c, t.replace("|", "｜"), comp, rel.split("/")[-1], rel,
                ("[原文](%s)" % url) if url else "—"))
        with open(os.path.join(args.out, "CATALOG.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print("CATALOG", len(rows), "rows")


if __name__ == "__main__":
    main()
