#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把表格 HTML 渲染成高清 PNG，用于插入公众号正文。

表格一律走图片：公众号 HTML <table> 在手机端容易横向溢出，且字号不可控。

用法：
    python3 render_table.py <table.html> <out.png> [--width 375] [--scale 4]

table.html 只需包含表格本身的 HTML（可带 <style>），脚本会自动包上 375px 宽的
容器、测量真实内容高度，再以 4 倍像素密度截图为 PNG（1500px 宽）。

关键点：先 --dump-dom 读 getBoundingClientRect().height 拿到精确高度，
再按该高度截图，避免图片底部出现大片空白。
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    shutil.which("chromium") or "",
    shutil.which("google-chrome") or "",
]

WRAP = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#fff;font-family:-apple-system,"PingFang SC","Helvetica Neue",sans-serif;}}
.wrap{{width:{w}px;padding:0;box-sizing:border-box;background:#fff;}}
</style></head><body><div class="wrap">{t}</div>
<script>document.body.setAttribute("data-h", document.querySelector(".wrap").getBoundingClientRect().height);</script>
</body></html>"""


def find_chrome():
    for c in CHROME_CANDIDATES:
        if c and os.path.exists(c):
            return c
    sys.exit("找不到 Chrome/Edge/Chromium，请先安装或改 CHROME_CANDIDATES")


def measure(chrome, path, width, profile):
    """用 --dump-dom 读出 .wrap 的真实高度"""
    out = subprocess.run(
        [chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
         "--user-data-dir=" + profile, "--window-size=%d,200" % width, "--dump-dom",
         "file://" + path],
        capture_output=True, text=True, timeout=60).stdout
    m = re.search(r'data-h="([0-9.]+)"', out)
    if not m:
        sys.exit("未能测出表格高度，检查 HTML 是否含 .wrap 容器")
    return int(float(m.group(1))) + 2   # +2 防止末行被裁


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--width", type=int, default=375, help="渲染宽度，公众号手机正文宽 375")
    ap.add_argument("--scale", type=int, default=4, help="像素密度倍数")
    args = ap.parse_args()

    chrome = find_chrome()
    table = open(args.src, encoding="utf-8").read()
    # 源文件若已是完整 HTML 则直接用，否则包一层
    if "<body" in table.lower():
        wrapped = table
    else:
        wrapped = WRAP.format(w=args.width, t=table)

    profile = tempfile.mkdtemp(prefix="chr-prof-")
    tmp = os.path.join(profile, "t.html")
    open(tmp, "w", encoding="utf-8").write(wrapped)

    h = measure(chrome, tmp, args.width, profile)
    subprocess.run(
        [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + profile, "--force-device-scale-factor=%d" % args.scale,
         "--window-size=%d,%d" % (args.width, h),
         "--screenshot=" + os.path.abspath(args.out),
         "--virtual-time-budget=4000", "file://" + tmp],
        capture_output=True, timeout=120)

    shutil.rmtree(profile, ignore_errors=True)
    if not os.path.exists(args.out):
        sys.exit("截图失败")
    print("written: %s  (%dx%d @%dx, 源高度 %dpx)"
          % (args.out, args.width * args.scale, h * args.scale, args.scale, h))


if __name__ == "__main__":
    main()
