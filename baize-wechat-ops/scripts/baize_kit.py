# -*- coding: utf-8 -*-
"""复旦白泽公众号排版组件库。

用法：在文章构建脚本里 import 本模块，用组件函数拼出 parts 列表，最后调 build_page()。

    import sys; sys.path.insert(0, "<skill>/scripts")
    from baize_kit import *

    parts = []
    parts.append(lead_header("导言"))
    parts.append(p("正文……" + b("加粗强调")))
    parts.append(chip("01", "章节标题"))
    parts.append(figure("01.jpg", "图注"))
    open("out.html", "w", encoding="utf-8").write(build_page(parts, TITLE, DIGEST))

所有颜色、字号、间距均来自白泽现行模板，不要随意改动；需要变体时改 tokens 里的常量。
"""
import base64
import html as _html
import os
import re

# ───────────────────────── 设计令牌 ─────────────────────────
NAVY = "rgb(2, 21, 89)"        # 主色：深海军蓝（章节编号、强调、表格表头）
LBLUE = "rgb(232, 240, 246)"   # 浅蓝标题条底色
BLUE = "rgb(95, 156, 239)"     # 蓝色左边框强调块
RED = "rgb(209, 36, 7)"        # 红色小标题 / 待填标记
ORANGE = "rgb(249, 110, 87)"   # 橙色左边框强调块
BODY = "rgb(62, 62, 62)"       # 正文
CAP = "rgb(160, 160, 160)"     # 图注
PANEL = "rgb(234, 244, 251)"   # 浅蓝面板（链接区、表格高亮行）
LINEBLUE = "rgb(84, 183, 255)" # 导言小节头分隔线
TAN = "rgb(218, 194, 171)"     # 免责声明分隔线
GRAY = "rgb(96, 95, 96)"       # 次要文字（免责声明正文、研究团队框）
META = "rgba(127, 127, 127, 0.94)"  # 署名栏
HAIR = "rgb(230, 230, 230)"    # 表格行分隔线
GROUPBG = "rgb(246, 246, 246)" # 表格分组标题行底色

P_STYLE = ("margin: 0px 0px 16px; padding: 0px; font-size: 16px; line-height: 1.8; "
           "color: %s; text-align: justify; letter-spacing: 0.5px; word-break: break-word;" % BODY)

# 公众号正文区宽度上限（px）
ARTICLE_MAX_W = 677


# ───────────────────────── 行内与段落 ─────────────────────────
def b(t):
    """正文内加粗强调（同正文色，不用主色）"""
    return '<strong style="font-weight: bold; color: %s;">%s</strong>' % (BODY, t)


def p(inner, style=P_STYLE):
    """正文段落"""
    return '<p style="%s">%s</p>' % (style, inner)


# ───────────────────────── 章节结构（默认 WeChat 原生 flex；*_cell 供秀米二次编辑） ─────────────────────────
def _pad_num(num):
    if isinstance(num, int) or (isinstance(num, str) and num.isdigit() and len(num) == 1):
        return "0%s" % num
    return str(num)


def chip(num, title):
    """白泽章节头（默认公众号原生 flex，直粘 mp.weixin.qq.com 不拉宽编号块）。num 传 "01"；传 "1" 自动补零。"""
    num = _pad_num(num)
    return (
        '<section style="display: flex; align-items: flex-end; margin: 34px 0px 18px; box-sizing: border-box;">'
        '<section style="background-color: %s; color: #ffffff; font-size: 19px; font-weight: bold; '
        'padding: 6px 14px; border-top-left-radius: 21px; border-bottom-right-radius: 21px; '
        'line-height: 1.4; letter-spacing: 0px; white-space: nowrap; flex: 0 0 auto; box-sizing: border-box;">%s</section>'
        '<section style="width: 7px; height: 7px; border-radius: 50%%; background-color: #000000; '
        'margin: 0px 2px 5px -2px; flex: 0 0 auto; font-size: 0px; line-height: 0px; overflow: hidden;">&nbsp;</section>'
        '<section style="background-color: %s; color: %s; font-size: 19px; font-weight: bold; '
        'padding: 9px 19px; border-top-left-radius: 21px; border-bottom-right-radius: 21px; '
        'line-height: 1.4; flex: 1 1 auto; box-sizing: border-box;">%s</section>'
        '</section>' % (NAVY, num, LBLUE, NAVY, title)
    )


def chip_cell(num, title):
    """白泽章节头（table-cell 备选，仅在经秀米粘贴二次编辑时使用）。"""
    num = _pad_num(num)
    return (
        '<table style="width:100%%;border-collapse:collapse;table-layout:auto;border:none;margin:34px 0px 18px;">'
        '<tr>'
        '<td style="border:none;padding:0;width:1%%;white-space:nowrap;vertical-align:bottom;">'
        '<section style="background-color:%s;color:#ffffff;font-size:19px;font-weight:bold;padding:6px 14px;'
        'border-top-left-radius:21px;border-bottom-right-radius:21px;line-height:1.4;text-align:center;'
        'letter-spacing:0px;white-space:nowrap;box-sizing:border-box;">%s</section>'
        '</td>'
        '<td style="border:none;padding:0px 2px;width:1%%;white-space:nowrap;vertical-align:bottom;'
        'text-align:center;box-sizing:border-box;">'
        '<section style="width:7px;height:7px;border-radius:50%%;background-color:#000000;'
        'margin:0px auto 5px;font-size:0px;line-height:0px;overflow:hidden;">&nbsp;</section>'
        '</td>'
        '<td style="border:none;padding:0;width:99%%;vertical-align:bottom;">'
        '<section style="background-color:%s;color:%s;font-size:19px;font-weight:bold;padding:9px 19px;'
        'border-top-left-radius:21px;border-bottom-right-radius:21px;line-height:1.4;box-sizing:border-box;">%s</section>'
        '</td></tr></table>' % (NAVY, num, LBLUE, NAVY, title)
    )


def lead_header(text):
    """无编号小节头（导言 / 结语，默认公众号原生 flex）：深蓝文字 + 1px 浅蓝细线。"""
    return (
        '<section style="display: flex; align-items: center; margin: 30px 0px 16px; box-sizing: border-box;">'
        '<section style="font-size: 19px; font-weight: bold; color: %s; flex: 0 0 auto; '
        'letter-spacing: 1px; white-space: nowrap;">%s</section>'
        '<section style="flex: 1 1 auto; height: 1px; line-height: 1px; font-size: 0px; '
        'background-color: %s; margin: 0px 0px 0px 10px; overflow: hidden;">&nbsp;</section>'
        '</section>' % (NAVY, text, LINEBLUE)
    )


def lead_header_cell(text):
    """无编号小节头（table-cell 备选，仅经秀米粘贴二次编辑时使用）。"""
    return (
        '<table style="width:100%%;border-collapse:collapse;table-layout:auto;border:none;margin:30px 0px 16px;">'
        '<tr>'
        '<td style="border:none;padding:0px 10px 0px 0px;width:1%%;white-space:nowrap;vertical-align:middle;'
        'font-size:19px;font-weight:bold;color:%s;letter-spacing:1px;">%s</td>'
        '<td style="border:none;padding:0;width:99%%;vertical-align:middle;">'
        '<section style="display:block;height:1px;line-height:1px;font-size:0px;'
        'background-color:%s;overflow:hidden;">&nbsp;</section></td>'
        '</tr></table>' % (NAVY, text, LINEBLUE)
    )


def subhead(text):
    """红色小标题，用于章节内的（1）（2）（3）分层"""
    return ('<p style="margin: 28px 0px 14px; padding: 0px; font-size: 18px; font-weight: bold; '
            'color: %s; line-height: 1.6; letter-spacing: 0.5px;">%s</p>' % (RED, text))


def callout(inner, color=BLUE):
    """左边框强调块。color: BLUE（默认）/ ORANGE / NAVY"""
    return ('<section style="border-left: 3px solid %s; padding: 10px 12px; margin: 14px 0px;">'
            '<p style="margin: 0px; padding: 0px; font-size: 16px; line-height: 1.8; color: %s; '
            'text-align: justify; letter-spacing: 0.5px;">%s</p></section>' % (color, BODY, inner))


def label_callout(label, text, color=BLUE):
    """带加粗前缀的强调块：「标签：说明」"""
    return callout('<strong style="font-weight: bold; color: %s;">%s</strong>%s' % (color, label, text), color)


def num_item(n, label, text):
    """深蓝方块编号列表项（默认公众号原生 flex，直粘 mp.weixin.qq.com 稳定不拆列）。"""
    return (
        '<section style="display: flex; align-items: flex-start; margin: 14px 0px; box-sizing: border-box;">'
        '<section style="width: 26px; height: 26px; line-height: 26px; text-align: center; '
        'background-color: %s; color: #ffffff; font-size: 14px; font-weight: bold; '
        'border-radius: 6px; letter-spacing: 0px; text-indent: 0px; flex: 0 0 auto; '
        'margin: 3px 10px 0px 0px; box-sizing: border-box;">%s</section>'
        '<section style="flex: 1 1 auto; font-size: 16px; line-height: 1.8; color: %s; '
        'text-align: justify; letter-spacing: 0.5px; word-break: break-word; box-sizing: border-box;">'
        '<strong style="font-weight: bold; color: %s;">%s</strong>%s</section></section>'
        % (NAVY, n, BODY, NAVY, label, text)
    )


def num_item_cell(n, label, text):
    """深蓝方块编号列表项（table-cell 备选，仅经秀米粘贴二次编辑时使用）。"""
    return (
        '<table style="width:100%%;border-collapse:collapse;table-layout:auto;border:none;margin:14px 0px;">'
        '<tr>'
        '<td style="border:none;padding:3px 10px 0px 0px;width:1%%;white-space:nowrap;'
        'vertical-align:top;box-sizing:border-box;">'
        '<section style="width:26px;height:26px;line-height:26px;text-align:center;background-color:%s;'
        'color:#ffffff;font-size:14px;font-weight:bold;border-radius:6px;'
        'letter-spacing:0px;text-indent:0px;padding:0px;margin:0px;box-sizing:border-box;">%s</section></td>'
        '<td style="border:none;padding:0;width:99%%;vertical-align:top;font-size:16px;line-height:1.8;color:%s;'
        'text-align:justify;letter-spacing:0.5px;word-break:break-word;">'
        '<strong style="font-weight:bold;color:%s;">%s</strong>%s</td>'
        '</tr></table>' % (NAVY, n, BODY, NAVY, label, text)
    )


# ───────────────────────── 图片 ─────────────────────────
def img_b64(path):
    """图片转 base64 内嵌，粘贴到公众号后台时自动上传"""
    mime = "image/png" if path.lower().endswith(".png") else "image/jpeg"
    with open(path, "rb") as f:
        return "data:%s;base64,%s" % (mime, base64.b64encode(f.read()).decode())


def figure(path, caption):
    """插图 + 灰色居中图注。path 传本地文件路径。"""
    return (
        '<section style="margin: 22px 0px 8px; text-align: center;">'
        '<img src="%s" style="width: 100%%; max-width: 100%%; display: block; margin: 0px auto; '
        'border-radius: 4px;" /></section>'
        '<p style="margin: 8px 0px 24px; padding: 0px; text-align: center; font-size: 12px; '
        'line-height: 1.7; color: %s;">%s</p>' % (img_b64(path), CAP, caption)
    )


def swipe_gallery(paths, caption, card_pct=78):
    """公众号与秀米均支持的左右滑动组图（overflow-x:auto + 百分比宽轨道 + inline-block 卡片）。

    paths: 本地图片路径列表（建议每张宽 ≤ 1080px，同组图片高宽比一致）。
    card_pct: 单张卡片占屏宽百分比，默认 78（右侧露出下一张卡片边缘提示可滑动）。
    """
    n = len(paths)
    track_pct = card_pct * n
    item_pct = 100.0 / n
    cards = []
    for i, path in enumerate(paths):
        pr = "10px" if i < n - 1 else "0px"
        cards.append(
            '<section style="display:inline-block;vertical-align:top;width:%.4f%%;'
            'padding-right:%s;box-sizing:border-box;">'
            '<section style="max-width:100%%;display:block;line-height:0;border-radius:8px;'
            'overflow:hidden;box-sizing:border-box;">'
            '<img src="%s" style="width:100%%;max-width:100%%;display:block;" />'
            '</section></section>' % (item_pct, pr, img_b64(path))
        )
    return (
        '<section style="display:inline-block;width:100%%;vertical-align:top;overflow-x:auto;'
        '-webkit-overflow-scrolling:touch;margin:20px 0px 8px;padding:2px 0px 8px;box-sizing:border-box;">'
        '<section style="width:%d%%;max-width:%d%% !important;overflow-x:hidden;font-size:0px;'
        'line-height:0;box-sizing:border-box;">%s</section></section>'
        '<p style="margin:6px 0px 24px;padding:0px;text-align:center;font-size:12px;'
        'line-height:1.7;color:%s;">← 左右滑动查看完整轨迹（%s，共 %d 张） →</p>'
        % (track_pct, track_pct, "".join(cards), CAP, caption, n)
    )


def table_img(path, caption):
    """表格图片 + 图注。表格一律走图片，不要用 HTML <table>。"""
    return (
        '<section style="margin: 20px 0px 8px; text-align: center;">'
        '<img src="%s" style="width: 100%%; max-width: 100%%; display: block; margin: 0px auto;" />'
        '</section>'
        '<p style="margin: 8px 0px 24px; padding: 0px; text-align: center; font-size: 12px; '
        'line-height: 1.7; color: %s;">%s</p>' % (img_b64(path), CAP, caption)
    )


# ───────────────────────── 表格 HTML（供渲染成图片） ─────────────────────────
def table_html(head, rows, widths=None, group_rows=(), highlight_rows=(), first_col_left=True):
    """生成用于渲染成 PNG 的表格 HTML（不含 <html>/<body> 外壳）。

    head: 表头文字列表
    rows: 行数据列表，每行是单元格字符串列表；单元格可含 <strong>
    widths: 各列宽度百分比列表，默认均分
    group_rows: {行索引: 分组标题} —— 在该行之前插入跨列的灰色分组标题行
    highlight_rows: 需要浅蓝底 + 海军蓝字的行索引集合（用于「本文方法」或「加装护栏」行）
    first_col_left: 首列左对齐，其余居中
    """
    n = len(head)
    widths = widths or ["%d%%" % (100 // n)] * n
    ths = "".join(
        '<th style="background-color:%s;color:#fff;font-weight:bold;font-size:11px;'
        'padding:5px 2px;text-align:%s;vertical-align:middle;border:1px solid %s;line-height:1.25;width:%s;">%s</th>'
        % (NAVY, "left" if (i == 0 and first_col_left) else "center", NAVY, widths[i], h)
        for i, h in enumerate(head))

    trs = []
    for idx, r in enumerate(rows):
        if idx in group_rows:
            trs.append(
                '<tr><td colspan="%d" style="background-color:%s;padding:4px 5px;font-size:10px;'
                'font-weight:bold;color:%s;border-bottom:1px solid %s;line-height:1.3;">%s</td></tr>'
                % (n, GROUPBG, NAVY, HAIR, group_rows[idx]))
        hl = idx in highlight_rows
        bg = "background-color:%s;" % PANEL if hl else ""
        col = NAVY if hl else BODY
        tds = []
        for i, cell in enumerate(r):
            align = "left" if (i == 0 and first_col_left) else "center"
            size = "10.5px" if i == 0 else "11px"
            pad = "4px 5px" if i == 0 else "4px 2px"
            tds.append('<td style="%spadding:%s;border-bottom:1px solid %s;text-align:%s;vertical-align:middle;'
                       'font-size:%s;color:%s;line-height:1.3;word-break:break-word;">%s</td>'
                       % (bg, pad, HAIR, align, size, col, cell))
        trs.append("<tr>" + "".join(tds) + "</tr>")

    return ('<table style="width:100%%;table-layout:fixed;border-collapse:collapse;'
            'border-spacing:0;"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>'
            % (ths, "".join(trs)))


# ───────────────────────── 文末固定区块 ─────────────────────────
def link_panel(items):
    """浅蓝链接面板。items: [(emoji+标题, [url, ...]), ...]

    公众号正文外链通常不可点击，长 URL 用 12px + break-all 单独成行。
    """
    out = ['<section style="background-color: %s; padding: 18px 20px; margin: 22px 0px;">' % PANEL]
    for i, (label, urls) in enumerate(items):
        last = (i == len(items) - 1)
        out.append('<p style="margin: 0px 0px 6px; padding: 0px; font-size: 15px; line-height: 1.8; '
                   'color: %s;"><strong style="font-weight: bold; color: %s;">%s</strong></p>'
                   % (BODY, NAVY, label))
        out.append('<p style="margin: 0px%s; padding: 0px; font-size: 12px; line-height: 1.8; '
                   'color: %s; word-break: break-all;">%s</p>'
                   % ("" if last else " 0px 14px", BODY, "<br>".join(urls)))
    out.append("</section>")
    return "".join(out)


def divider(glyph="◆", color=TAN):
    """居中分隔线（默认公众号原生 flex）：细线 + 字符 + 细线。"""
    return (
        '<section style="display: flex; align-items: center; margin: 30px 0px 12px; box-sizing: border-box;">'
        '<section style="flex: 1 1 auto; height: 1px; line-height: 1px; font-size: 0px; '
        'background-color: %s; overflow: hidden;">&nbsp;</section>'
        '<section style="flex: 0 0 auto; padding: 0px 10px; font-size: 13px; color: %s; white-space: nowrap;">%s</section>'
        '<section style="flex: 1 1 auto; height: 1px; line-height: 1px; font-size: 0px; '
        'background-color: %s; overflow: hidden;">&nbsp;</section></section>'
        % (color, color, glyph, color)
    )


def divider_cell(glyph="◆", color=TAN):
    """居中分隔线（table-cell 备选，仅经秀米粘贴二次编辑时使用）。"""
    return (
        '<table style="width:100%%;border-collapse:collapse;table-layout:auto;border:none;margin:30px 0px 12px;">'
        '<tr>'
        '<td style="border:none;padding:0;vertical-align:middle;width:46%%;">'
        '<section style="display:block;height:1px;line-height:1px;font-size:0px;'
        'background-color:%s;overflow:hidden;">&nbsp;</section></td>'
        '<td style="border:none;padding:0px 10px;vertical-align:middle;font-size:13px;'
        'color:%s;text-align:center;white-space:nowrap;width:1%%;">%s</td>'
        '<td style="border:none;padding:0;vertical-align:middle;width:46%%;">'
        '<section style="display:block;height:1px;line-height:1px;font-size:0px;'
        'background-color:%s;overflow:hidden;">&nbsp;</section></td>'
        '</tr></table>' % (color, color, glyph, color)
    )


def disclaimer(title, body):
    """免责声明（默认公众号原生 flex）。"""
    return (divider("◆", TAN) +
            '<section style="text-align:center;margin:0px 0px 24px;">'
            '<p style="margin:0px 0px 8px;padding:0px;font-size:15px;font-weight:bold;color:rgb(66,66,66);">%s</p>'
            '<p style="margin:0px;padding:0px;font-size:13px;line-height:1.9;color:%s;text-align:justify;">%s</p>'
            '</section>' % (title, GRAY, body))


def disclaimer_cell(title, body):
    """免责声明（table-cell 备选，仅经秀米粘贴二次编辑时使用）。"""
    return (divider_cell("◆", TAN) +
            '<section style="text-align:center;margin:0px 0px 24px;">'
            '<p style="margin:0px 0px 8px;padding:0px;font-size:15px;font-weight:bold;color:rgb(66,66,66);">%s</p>'
            '<p style="margin:0px;padding:0px;font-size:13px;line-height:1.9;color:%s;text-align:justify;">%s</p>'
            '</section>' % (title, GRAY, body))


def team_box(title, paragraphs):
    """研究团队框：浅粉底 + 细边框 + 居中标题。paragraphs 为已含 <strong> 的 HTML 片段列表。"""
    out = ['<section style="border: 1px solid %s; background-color: rgb(255, 251, 251); '
           'padding: 20px; margin: 24px 0px;">' % GRAY,
           '<p style="margin: 0px 0px 14px; padding: 0px; font-size: 16px; font-weight: bold; '
           'color: %s; text-align: center;">%s</p>' % (NAVY, title)]
    for i, para in enumerate(paragraphs):
        last = (i == len(paragraphs) - 1)
        size = "13px" if last else "14px"
        out.append('<p style="margin: 0px%s; padding: 0px; font-size: %s; line-height: 1.8; '
                   'color: %s; text-align: justify;">%s</p>'
                   % ("" if last else " 0px 10px", size, GRAY, para))
    out.append("</section>")
    return "".join(out)


def signature(fields):
    """右对齐署名栏。fields: [("供稿", "张三"), ...]；值为 None 时显示红色【待填】。"""
    ps = []
    for k, v in fields:
        val = ('<span style="color: %s;">【待填】</span>' % RED) if v is None else _html.escape(v)
        ps.append('<p style="margin: 0px; padding: 0px; text-align: right; font-size: 12px; '
                  'line-height: 2.2; color: %s;">%s：%s</p>' % (META, k, val))
    return '<section style="margin: 18px 0px 6px;">%s</section>' % "".join(ps)


def footer(name, slogan, cta_lines):
    """文末导流（默认公众号原生 flex）：黑色分隔线 + 团队名 + 口号 + 关注引导。"""
    return (
        divider("\\ | | /", "#000000") +
        '<section style="text-align:center;margin:0px 0px 6px;">'
        '<p style="margin:0px;padding:0px;font-size:14px;font-weight:bold;color:#000000;letter-spacing:1px;">%s</p>'
        '<p style="margin:4px 0px 0px;padding:0px;font-size:13px;color:#000000;letter-spacing:1px;">%s</p></section>'
        % (name, slogan) +
        "".join('<p style="margin:%s;padding:0px;text-align:center;font-size:12px;color:#000000;">%s</p>'
                % ("16px 0px 0px" if i == 0 else "0px", t)
                for i, t in enumerate(cta_lines))
    )


def footer_cell(name, slogan, cta_lines):
    """文末导流（table-cell 备选，仅经秀米粘贴二次编辑时使用）。"""
    return (
        divider_cell("\\ | | /", "#000000") +
        '<section style="text-align:center;margin:0px 0px 6px;">'
        '<p style="margin:0px;padding:0px;font-size:14px;font-weight:bold;color:#000000;letter-spacing:1px;">%s</p>'
        '<p style="margin:4px 0px 0px;padding:0px;font-size:13px;color:#000000;letter-spacing:1px;">%s</p></section>'
        % (name, slogan) +
        "".join('<p style="margin:%s;padding:0px;text-align:center;font-size:12px;color:#000000;">%s</p>'
                % ("16px 0px 0px" if i == 0 else "0px", t)
                for i, t in enumerate(cta_lines))
    )


# ───────────────────────── 元数据自动校验 ─────────────────────────
def audit_metadata(title, digest):
    """检查标题/摘要字数与摘要数字组数（如 2026、91.2% 各算 1 组），返回提示字典（不改稿）。"""
    num_groups = re.findall(r"\d+(?:[.,]\d+)?%?", digest)
    num_count = len(num_groups)
    density = sum(len(x) for x in num_groups) / max(len(digest), 1)
    return {
        "title_len": len(title),
        "title_ok": len(title) <= 64,
        "digest_len": len(digest),
        "digest_ok": len(digest) <= 120,
        "digest_digits": num_count,
        "digest_numbers": num_groups,
        "digest_digit_density": round(density * 100, 1),
        "digest_digit_ok": num_count <= 1,
    }


# ───────────────────────── 文末标准文案与一键装配 ─────────────────────────
STANDARD_DISCLAIMER = (
    "本文所载程序、技术方法仅面向合法合规的安全研究与教学场景，旨在提升网络安全防护能力，"
    "具有明确的技术研究属性。任何单位或个人未经授权，将本文内容用于攻击、破坏等非法用途的，"
    "由此引发的全部法律责任、民事赔偿及连带责任，均由行为人独立承担。"
)

TEAM_NAME = "复旦白泽战队"
TEAM_SLOGAN = "一个有情怀的安全团队"
CTA_LINES = [
    "还没有关注复旦白泽战队？",
    "公众号、小红书搜索：复旦白泽战队也能找到我们哦~",
]


def standard_tail(links=None, disclaimer_text=None, team=None, fields=None, cta_lines=None, compat=False):
    """按白泽公众号固定顺序一键装配文末模块（默认公众号原生 flex；经秀米二次编辑传 compat=True）。

    顺序：链接面板 → 免责声明 → 作者介绍/团队框 → 署名栏 → 团队导流。
    - links: [(标题, [url, ...]), ...]，None/空跳过
    - disclaimer_text: "standard" 用 STANDARD_DISCLAIMER；自定义字符串直接用；None 跳过
    - team: (标题, [段落HTML, ...])，None 跳过
    - fields: [("供稿", "张三"), ...]，值为 None 显示红色【待填】；None 跳过
    - cta_lines: 默认 CTA_LINES（2025 后小红书口径）；None 用默认，[] 跳过导流
    - compat: 保留参数以兼容旧调用；所有组件现已默认使用 table-cell 秀米兼容布局
    """
    out = []
    d_fn = disclaimer_cell if compat else disclaimer
    f_fn = footer_cell if compat else footer
    if links:
        out.append(link_panel(links))
    if disclaimer_text == "standard":
        out.append(d_fn("免责声明", STANDARD_DISCLAIMER))
    elif disclaimer_text:
        out.append(d_fn("免责声明", disclaimer_text))
    if team:
        out.append(team_box(team[0], team[1]))
    if fields:
        out.append(signature(fields))
    if cta_lines is None:
        cta_lines = CTA_LINES
    if cta_lines:
        out.append(f_fn(TEAM_NAME, TEAM_SLOGAN, cta_lines))
    return "".join(out)


# ───────────────────────── 页面外壳 ─────────────────────────
def build_page(parts, title, digest, title_short=None, hint_lines=(), img_dir="images"):
    """把 parts 拼成带「一键复制全文」工具条的完整 HTML 页面。

    返回可直接用浏览器打开的 HTML 字符串。
    """
    article = ('<section id="article" style="max-width: %dpx; margin: 0px auto; padding: 20px 16px; '
               'background-color: #ffffff; font-size: 16px; line-height: 1.8; color: %s; '
               "font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', "
               "'Microsoft YaHei', Arial, sans-serif; text-align: justify; letter-spacing: 0.5px; "
               'word-break: break-word;">%s</section>' % (ARTICLE_MAX_W, BODY, "".join(parts)))

    title_short = title_short or title
    tflag = "超出公众号 64 字上限" if len(title) > 64 else "可用"
    audit = audit_metadata(title, digest)
    audit_bits = []
    audit_bits.append("标题 %d 字（%s）" % (audit["title_len"], "超限" if not audit["title_ok"] else "合规"))
    audit_bits.append("摘要 %d 字（%s）" % (audit["digest_len"], "超限" if not audit["digest_ok"] else "合规"))
    audit_bits.append("摘要数字 %d 组（%s）" % (
        audit["digest_digits"],
        "建议减少数字（≤1 个关键值）" if not audit["digest_digit_ok"] else "符合少数字规范"))
    audit_text = " | ".join(audit_bits)
    if not (audit["title_ok"] and audit["digest_ok"] and audit["digest_digit_ok"]):
        audit_text = '<span style="color:%s;">注意：%s（只提示，不改稿）</span>' % (RED, audit_text)
    hints = "".join("<br>" + h for h in hint_lines)

    page = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>公众号排版稿 · __TITLE__</title>
<style>
  body { margin:0; background:#f2f3f5; font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",Arial,sans-serif; }
  .bar { position:sticky; top:0; z-index:10; background:#fff; border-bottom:1px solid #e5e6eb; padding:12px 16px; }
  .bar h1 { margin:0 0 8px; font-size:15px; color:#1d2129; }
  .btns { display:flex; gap:8px; flex-wrap:wrap; }
  button { border:none; border-radius:6px; padding:8px 14px; font-size:13px; cursor:pointer; }
  .primary { background:#021959; color:#fff; }
  .ghost { background:#f2f3f5; color:#1d2129; }
  .tip { margin:10px 16px 0; padding:10px 12px; background:#fff; border-radius:8px; font-size:12px; line-height:1.8; color:#4e5969; }
  .tip b { color:#021959; }
  .meta { margin:10px 16px 0; padding:12px; background:#fff; border-radius:8px; font-size:13px; line-height:1.8; color:#1d2129; }
  .meta .k { color:#86909c; }
  .stage { padding:16px 0 60px; }
  .stage.narrow #article { max-width:375px !important; }
  #toast { position:fixed; left:50%; bottom:40px; transform:translateX(-50%); background:rgba(0,0,0,.8); color:#fff; padding:10px 18px; border-radius:20px; font-size:13px; opacity:0; transition:opacity .25s; pointer-events:none; }
</style>
</head>
<body>
<div class="bar">
  <h1>公众号排版稿 · 发布前请先看下方提示</h1>
  <div class="btns">
    <button class="primary" onclick="copyArticle()">一键复制全文（带格式）</button>
    <button class="ghost" onclick="selectArticle()">选中正文 → 手动复制</button>
    <button class="ghost" onclick="toggleWidth()">切换 手机 / 桌面 预览</button>
  </div>
</div>
<div class="meta">
  <div><span class="k">原标题（__TLEN__ 字，__TFLAG__）：</span>__TITLE__</div>
  <div style="margin-top:6px;"><span class="k">备选短标题（__SLEN__ 字）：</span>__STITLE__</div>
  <div style="margin-top:6px;"><span class="k">摘要（__DLEN__ 字）：</span>__DIGEST__</div>
  <div style="margin-top:6px;"><span class="k">自动校验：</span>__DAUDIT__</div>
</div>
<div class="tip">
  <b>发布步骤：</b>① 点「一键复制全文」→ ② 打开公众号后台图文编辑器，在正文区 <b>Ctrl/Cmd + V</b> 粘贴 → ③ 标题、摘要填入上方文本 → ④ 检查红色【待填】处 → ⑤ 封面图按 2.35:1 大图 + 1:1 分享方图裁切，核心主体放在中间安全区。<br>
  <b>注意：</b>正文外链通常不可点击，建议把项目主页放进「阅读原文」。若粘贴后图片丢失，可把 <code>__IMGDIR__/</code> 目录里的图按正文顺序拖入对应位置。__HINTS__
</div>
<div class="stage" id="stage">
__ARTICLE__
</div>
<div id="toast"></div>
<script>
function toast(t){var e=document.getElementById('toast');e.textContent=t;e.style.opacity=1;setTimeout(function(){e.style.opacity=0},2200);}
function copyArticle(){
  var el=document.getElementById('article');
  var html=el.outerHTML, text=el.innerText;
  if(navigator.clipboard && window.ClipboardItem){
    var item=new ClipboardItem({'text/html':new Blob([html],{type:'text/html'}),'text/plain':new Blob([text],{type:'text/plain'})});
    navigator.clipboard.write([item]).then(function(){toast('已复制，去公众号后台粘贴吧');},function(){fallback();});
  } else { fallback(); }
}
function fallback(){ selectArticle(); toast('已选中正文，请按 Ctrl/Cmd + C 复制'); }
function selectArticle(){
  var el=document.getElementById('article');
  var r=document.createRange(); r.selectNodeContents(el);
  var s=window.getSelection(); s.removeAllRanges(); s.addRange(r);
}
function toggleWidth(){ document.getElementById('stage').classList.toggle('narrow'); }
</script>
</body>
</html>
"""
    return (page.replace("__TFLAG__", tflag)
                .replace("__SLEN__", str(len(title_short)))
                .replace("__STITLE__", _html.escape(title_short))
                .replace("__TLEN__", str(len(title)))
                .replace("__TITLE__", _html.escape(title))
                .replace("__DLEN__", str(len(digest)))
                .replace("__DIGEST__", _html.escape(digest))
                .replace("__DAUDIT__", audit_text)
                .replace("__IMGDIR__", img_dir)
                .replace("__HINTS__", hints)
                .replace("__ARTICLE__", article))
