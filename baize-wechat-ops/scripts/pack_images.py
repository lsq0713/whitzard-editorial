#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把配图打包成 zip，文件名用 UTF-8 编码（Windows 解压不乱码）。

macOS 自带的 `zip` 命令不设置 UTF-8 文件名标志位，Windows 上解压中文文件名会变成乱码。
本脚本用 Python zipfile 显式写入 UTF-8 名。

用法：
    python3 pack_images.py <images_dir> <out.zip>
"""
import os
import sys
import zipfile


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = sys.argv[1], sys.argv[2]
    files = sorted(f for f in os.listdir(src)
                   if f.lower().endswith((".jpg", ".jpeg", ".png", ".gif")))
    if not files:
        sys.exit("目录里没有图片：" + src)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            # 显式构造 ZipInfo，filename 以 str 传入即按 UTF-8 编码并置 flag bit 11
            zi = zipfile.ZipInfo(f, date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            with open(os.path.join(src, f), "rb") as fh:
                z.writestr(zi, fh.read())

    total = sum(os.path.getsize(os.path.join(src, f)) for f in files)
    print("written: %s  (%d 张, 原始 %.1fMB)" % (out, len(files), total / 1048576))
    for f in files:
        print("  " + f)


if __name__ == "__main__":
    main()
