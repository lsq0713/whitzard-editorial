#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""白泽公众号一键体检：只出报告，不改稿。

用法：
    python3 check_article.py 公众号排版稿.html [--source 原稿.md] [--tables-dir tables/] [--json]

检查项：
    标题/摘要字数与数字组数、残留 Markdown、flex/grid（秀米兼容）、
    花哨符号（含 tables/*.html 源文件）、旧版式、数据表残留、【待填】、
    文末口径、章节编号连续性、正文与原稿逐字比对（--source）。

退出码：存在 FAIL 时为 1，仅有 WARN 或全部通过为 0。
"""
import argparse
import difflib
import html as _html
from html.parser import HTMLParser
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from baize_kit import STANDARD_DISCLAIMER, audit_metadata  # noqa: E402

COLUMNS = [
    "成果分享", "研究分享", "白泽带你读论文", "白泽科普", "白泽AI威胁情报",
    "参会特辑", "参会小记", "活动回顾", "讲座回顾", "讲座预告", "课程分享",
    "人物访谈", "喜报", "录用速递", "白泽迎新", "白泽新闻", "年终总结",
    "求职成长记", "访谈资讯", "白泽ers日常", "前程似锦",
]

BLOCK_TAGS = {"p", "section", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br"}


def strip_tags(s):
    return _html.unescape(re.sub(r"<[^>]+>", "", s))


def norm_text(s):
    """归一化中文正文：去掉空白与零宽/不换行空格，用于逐字比对。"""
    s = _html.unescape(s)
    s = s.replace("\xa0", "").replace("\u200b", "").replace("\ufeff", "")
    s = re.sub(r"\s+", "", s)
    return s


def strip_markdown(md_text):
    """剥离 Markdown 标记与不进入 HTML 正文的表格/图片占位，保留正文可见文字。"""
    # 去掉 YAML frontmatter
    text = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", md_text, flags=re.S)
    # 去掉 HTML 注释
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    # 去掉 fenced code blocks 围栏行（保留代码文本）
    text = re.sub(r"(?m)^```[^\n]*\n?", "", text)
    # 去掉 Markdown 图片 ![alt](path)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)
    # 链接 [text](url) → text
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)

    lines = []
    in_table = False
    for raw in text.splitlines():
        s = raw.strip()
        # 跳过纯分隔线
        if re.match(r"^(?:[-*_]\s*){3,}$", s):
            in_table = False
            continue
        # 跳过 Markdown 表格行（表格在白泽规范中已渲染为 PNG 图片）
        if s.startswith("|") and s.endswith("|") and s.count("|") >= 2:
            in_table = True
            continue
        if in_table and re.match(r"^\|?[\s:|-]+\|?$", s):
            continue
        in_table = False
        # 去掉标题 #、引用 >、无序列表符号
        s = re.sub(r"^#{1,6}\s+", "", s)
        s = re.sub(r"^>\s*", "", s)
        s = re.sub(r"^[-*+]\s+", "", s)
        # 去掉有序列表前缀 "1. "（保留文字，避免与深蓝方块编号重复）
        s = re.sub(r"^\d+\.\s+", "", s)
        # 去掉行内加粗/斜体/代码反引号
        s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
        s = re.sub(r"__(.+?)__", r"\1", s)
        s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", s)
        s = re.sub(r"`([^`]+)`", r"\1", s)
        lines.append(s)
    return "\n".join(lines)


class _ArticleExtractor(HTMLParser):
    """按标签嵌套深度提取 id="article" 的内部 HTML，避免贪婪正则越界。"""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.depth = 0
        self.in_article = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        if not self.in_article and tag == "section" and attr_dict.get("id") == "article":
            self.in_article = True
            self.depth = 1
            return
        if self.in_article:
            if tag == "section":
                self.depth += 1
            self.parts.append(self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        if self.in_article:
            self.parts.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if self.in_article:
            if tag == "section":
                self.depth -= 1
                if self.depth == 0:
                    self.in_article = False
                    return
            self.parts.append("</%s>" % tag)

    def handle_data(self, data):
        if self.in_article:
            self.parts.append(data)

    def handle_entityref(self, name):
        if self.in_article:
            self.parts.append("&%s;" % name)

    def handle_charref(self, name):
        if self.in_article:
            self.parts.append("&#%s;" % name)


class _VisibleTextExtractor(HTMLParser):
    """提取 HTML 可见正文文本（排除纯装饰分隔符号与 script/style）。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.buf = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in BLOCK_TAGS and self.buf and not self.buf[-1].endswith("\n"):
            self.buf.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip > 0:
            self.skip -= 1
        elif tag in BLOCK_TAGS and self.buf and not self.buf[-1].endswith("\n"):
            self.buf.append("\n")

    def handle_data(self, data):
        if self.skip == 0:
            self.buf.append(data)


def extract_visible_text(fragment):
    parser = _VisibleTextExtractor()
    parser.feed(fragment)
    parser.close()
    text = "".join(parser.buf)
    # 去掉纯装饰分割符
    text = re.sub(r"\\\s*\|\s*\|\s*/", "", text)
    text = text.replace("◆", "")
    return text


def meta_value(text, label):
    m = re.search(r'<span class="k">%s[^：]*：</span>(.*?)</div>' % re.escape(label), text)
    return _html.unescape(m.group(1)).strip() if m else ""


def extract_title(text):
    t = meta_value(text, "原标题")
    if t:
        return t
    m = re.search(r"<title>(.*?)</title>", text, re.S)
    if not m:
        return ""
    raw = _html.unescape(m.group(1)).strip()
    if "·" in raw:
        return raw.split("·", 1)[1].strip()
    return raw


def extract_article(html_text):
    parser = _ArticleExtractor()
    parser.feed(html_text)
    parser.close()
    return "".join(parser.parts) if parser.parts else html_text


def find_data_tables(article):
    """识别正文中的数据表（排除布局用 border:none 的无表头表格）。"""
    hits = []
    for m in re.finditer(r"<table\b([^>]*)>([\s\S]*?)</table>", article, re.I):
        attrs, inner = m.group(1), m.group(2)
        if re.search(r"<(?:th|thead)\b", inner, re.I):
            hits.append(m.group(0))
            continue
        is_layout = bool(re.search(r"border\s*:\s*none", attrs, re.I))
        rows = len(re.findall(r"<tr\b", inner, re.I))
        has_cell_border = bool(re.search(r"border(?:-(?:top|bottom|left|right))?\s*:\s*1px\s+solid", inner, re.I))
        if not is_layout and rows >= 2:
            hits.append(m.group(0))
        elif is_layout and rows >= 2 and has_cell_border:
            hits.append(m.group(0))
    return hits


def find_chip_numbers(article):
    """只提取白泽深蓝章节编号块（chip）里的两位或三位数字。"""
    nums = []
    pat = re.compile(r'<section[^>]*background-color\s*:\s*rgb\(\s*2\s*,\s*21\s*,\s*89\s*\)[^>]*>\s*(\d{2,3})\s*</section>', re.I)
    for x in pat.findall(article):
        nums.append(int(x))
    return nums


def trim_tail_boilerplate(text):
    """裁掉成稿文末的固定模板文字（免责声明/团队导流），仅保留文章自身正文用于比对。"""
    # 若原稿没有这些模板，在比对前仅截断标准导流与标准免责声明
    markers = [
        "还没有关注复旦白泽战队？",
        "公众号、小红书搜索：复旦白泽战队也能找到我们哦~",
    ]
    out = text
    for mk in markers:
        idx = out.find(mk)
        if idx != -1:
            out = out[:idx]
    return out


def check(article, title, digest, source_text=None, tables_dir=None, xiumi=False):
    issues = []

    def add(level, category, message, detail=""):
        issues.append({"level": level, "category": category, "message": message, "detail": detail})

    # 1. 标题 / 摘要 / 数字组数
    if title:
        a = audit_metadata(title, digest)
        if not a["title_ok"]:
            add("FAIL", "标题", "标题 %d 字，超出 64 字上限" % a["title_len"])
        prefix = title.split("|")[0].strip() if "|" in title else ""
        if prefix and not any(prefix.startswith(c) or c in prefix for c in COLUMNS):
            add("WARN", "标题", "栏目前缀「%s」不在已知栏目表中，请确认" % prefix)
        if not digest:
            add("WARN", "摘要", "未提取到摘要")
        else:
            if not a["digest_ok"]:
                add("FAIL", "摘要", "摘要 %d 字，超出 120 字上限" % a["digest_len"])
            if not a["digest_digit_ok"]:
                add("WARN", "摘要", "摘要含 %d 组数字（%s），建议最多保留 1 个关键值" %
                    (a["digest_digits"], "、".join(a.get("digest_numbers", []))))
    else:
        add("WARN", "标题", "未从 build_page 的 meta 区提取到标题，跳过标题/摘要字数检查")

    body_text = strip_tags(article)

    # 2. 残留 Markdown
    md_patterns = [
        (r"(?m)^\s*#{1,6}\s+\S", "标题标记 #"),
        (r"\*\*[^*\n]+\*\*", "加粗标记 **"),
        (r"\[[^\]]+\]\([^)]+\)", "Markdown 链接 [text](url)"),
        (r"(?m)^\s*[-*+]\s+\S", "列表标记 - / *"),
    ]
    for pat, name in md_patterns:
        hits = re.findall(pat, body_text)
        if hits:
            add("FAIL", "残留 Markdown", "发现 %s（%d 处）" % (name, len(hits)),
                "；".join(hits[:3]))

    # 3. 公众号与秀米兼容：默认直粘公众号推荐 flex（仅 --xiumi 模式才告警 flex）；布局 <table> 禁止 table-layout:fixed
    if xiumi:
        for prop in ("flex", "grid"):
            hits = re.findall(r"display\s*:\s*%s\b" % prop, article, re.I)
            if hits:
                add("WARN", "秀米兼容", "正文含 display:%s（%d 处），经秀米粘贴可能错位；改用 *_cell 组件" %
                    (prop, len(hits)))
    else:
        grid_hits = re.findall(r"display\s*:\s*grid\b", article, re.I)
        if grid_hits:
            add("WARN", "公众号兼容", "正文含 display:grid（%d 处），建议改用 flex 或 inline-block" % len(grid_hits))
    td_line_bugs = re.findall(r"<td\b[^>]*height\s*:\s*1px[^>]*background-color", article, re.I)
    if td_line_bugs:
        add("FAIL", "秀米兼容", "发现 %d 处把 height:1px 与 background-color 直接写在 <td> 上，会被同行文字撑成粗色块" %
            len(td_line_bugs))
    fixed_layout_bugs = re.findall(r"<table\b[^>]*border\s*:\s*none[^>]*table-layout\s*:\s*fixed|<table\b[^>]*table-layout\s*:\s*fixed[^>]*border\s*:\s*none", article, re.I)
    if fixed_layout_bugs:
        add("FAIL", "公众号兼容", "发现 %d 处布局用 <table> 使用了 table-layout:fixed，粘贴到公众号编辑器后会被强行对半拆成 50%%/50%% 列宽；直粘公众号请改用原生 flex 组件" %
            len(fixed_layout_bugs))

    # 4. 花哨符号（正文 + tables/*.html 源文件）
    fancy = re.findall(r"[·×／＋○]", body_text)
    if fancy:
        add("WARN", "花哨符号", "正文发现禁用/慎用符号 %s（共 %d 处）" %
            (" ".join(sorted(set(fancy))), len(fancy)))
    if tables_dir and os.path.isdir(tables_dir):
        for fname in sorted(os.listdir(tables_dir)):
            if not fname.lower().endswith(".html"):
                continue
            fpath = os.path.join(tables_dir, fname)
            t_text = strip_tags(open(fpath, encoding="utf-8").read())
            t_fancy = re.findall(r"[·×／＋○]", t_text)
            if t_fancy:
                add("WARN", "花哨符号", "表格源文件 %s 发现禁用/慎用符号 %s（共 %d 处）" %
                    (fname, " ".join(sorted(set(t_fancy))), len(t_fancy)))

    # 5. 旧版式
    old = re.findall(r"(?:PART|Part)\.\d+|^[一二三四五六七八九十]+、", body_text, re.M)
    if old:
        add("WARN", "旧版式", "发现旧章节编号 %s，新稿应统一 chip(\"01\", ...)" % "、".join(old[:5]))

    # 6. 数据表残留（布局用 table 允许，数据表不允许）
    data_tables = find_data_tables(article)
    if data_tables:
        add("FAIL", "表格", "正文发现 %d 个数据表 <table>，应渲染为 PNG 图片" % len(data_tables))

    # 7. 待填项
    todo = body_text.count("【待填】")
    if todo:
        add("WARN", "待填项", "仍有 %d 处红色【待填】，发布前须补齐" % todo)

    # 8. 文末口径
    if STANDARD_DISCLAIMER[:24] not in body_text:
        add("WARN", "免责声明", "未发现逐字标准免责声明（涉及攻击/漏洞/实测的稿件必加）")
    if "公众号、小红书搜索" not in body_text:
        add("FAIL", "文末导流", "未发现现行「公众号、小红书搜索」导流")
    for legacy in ("公众号、知乎、微博", "内容源于网络", "本站不承担任何连带责任", "本站仅做备份收录"):
        if legacy in body_text:
            add("FAIL", "文末口径", "发现停用/转载站口径：「%s」" % legacy)

    # 9. 章节编号连续性
    nums = find_chip_numbers(article)
    if nums:
        expected = list(range(1, len(nums) + 1))
        if nums != expected:
            add("WARN", "章节编号", "编号序列为 %s，应为 %s" % (nums, expected))

    # 10. 正文逐字比对（剥离原稿 Markdown 语法，提取成稿全部可见文字含 callout/标题/列表）
    if source_text is not None:
        got_raw = extract_visible_text(article)
        want_raw = strip_markdown(source_text)
        # 若原稿不含标准导流/署名尾巴，仅比对主体时去掉成稿尾部标准导流
        if "还没有关注复旦白泽战队？" not in want_raw:
            got_raw = trim_tail_boilerplate(got_raw)
        got = norm_text(got_raw)
        want = norm_text(want_raw)
        if got == want:
            add("PASS", "正文比对", "正文与 --source 原稿逐字一致（%d 字）" % len(want))
        else:
            sm = difflib.SequenceMatcher(None, want, got, autojunk=False)
            diffs = [op for op in sm.get_opcodes() if op[0] != "equal"]
            sample = []
            for tag, i1, i2, j1, j2 in diffs[:5]:
                sample.append("%s：原文「%s」→ 成稿「%s」" %
                              ({"replace": "改动", "delete": "删除", "insert": "新增"}[tag],
                               want[i1:i2][:40], got[j1:j2][:40]))
            add("WARN", "正文比对",
                "成稿（含标题/图注/文末模块 %d 字）与原稿（去 Markdown 后 %d 字）存在 %d 处差异，请人工复核是否仅为图注/编号/署名等排版要素" %
                (len(got), len(want), len(diffs)),
                "\n  ".join(sample))

    return issues


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", help="build_page() 生成的 HTML 预览页")
    ap.add_argument("--source", help="原始文案（Markdown / 纯文本），用于正文逐字比对")
    ap.add_argument("--tables-dir", help="tables/ 目录路径（默认自动检测 HTML 同级或父级 tables/）")
    ap.add_argument("--xiumi", action="store_true", help="启用秀米兼容检查（告警 display:flex）")
    ap.add_argument("--json", action="store_true", help="输出 JSON 报告")
    args = ap.parse_args()

    text = open(args.html, encoding="utf-8").read()
    title = extract_title(text)
    digest = meta_value(text, "摘要")
    source_text = open(args.source, encoding="utf-8").read() if args.source else None

    tables_dir = args.tables_dir
    if not tables_dir:
        html_dir = os.path.dirname(os.path.abspath(args.html))
        for cand in (os.path.join(html_dir, "tables"), os.path.join(os.path.dirname(html_dir), "tables")):
            if os.path.isdir(cand):
                tables_dir = cand
                break

    issues = check(extract_article(text), title, digest, source_text, tables_dir=tables_dir, xiumi=args.xiumi)

    fails = [i for i in issues if i["level"] == "FAIL"]
    warns = [i for i in issues if i["level"] == "WARN"]
    passes = [i for i in issues if i["level"] == "PASS"]

    if args.json:
        print(json.dumps({"fail": len(fails), "warn": len(warns), "pass": len(passes), "issues": issues},
                         ensure_ascii=False, indent=2))
    else:
        print("白泽公众号体检报告：%s" % args.html)
        print("结论：FAIL %d / WARN %d / PASS %d" % (len(fails), len(warns), len(passes)))
        for level, label in (("FAIL", "必须修复"), ("WARN", "人工确认"), ("PASS", "通过")):
            group = [i for i in issues if i["level"] == level]
            if not group:
                continue
            print("\n[%s]" % label)
            for i in group:
                line = "  - [%s] %s" % (i["category"], i["message"])
                if i["detail"]:
                    line += "\n    " + i["detail"]
                print(line)
        print("\n提示：本脚本只出报告，不修改任何稿件。")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
