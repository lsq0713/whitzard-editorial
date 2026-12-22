#!/usr/bin/env bash
# 把论文/报告里的矢量图（PDF）渲染成公众号用的高清 JPEG。
#
# 用法：
#   ./render_figure.sh <in.pdf> <out.jpg> [width=2400]
#   ./render_figure.sh <dir-of-pdfs> <outdir> [width=2400]   # 批量，按文件名排序输出 01.jpg 02.jpg ...
#
# 为什么不用素材包里现成的 JPG：论文源文件里的图是矢量 PDF，无损；素材包给的
# 往往是 1400px 宽的有损 JPEG。从 PDF 源头渲染可任意放大且文字边缘干净。
#
# 宽度选择：公众号正文在手机上约 375 CSS px，2x 屏即 750px；取 2400px 留足余量，
# 微信会自行压缩。原生尺寸很小的图（如单栏 315px 宽）按比例降到 1800/2000 即可，
# 避免无意义的超大文件。
set -euo pipefail

command -v pdftoppm >/dev/null || { echo "需要 pdftoppm：brew install poppler" >&2; exit 1; }

WIDTH="${3:-2400}"

if [[ -d "$1" ]]; then
  mkdir -p "$2"
  i=1
  while IFS= read -r f; do
    out=$(printf "%s/%02d.jpg" "$2" "$i")
    pdftoppm -jpeg -jpegopt quality=95 -singlefile -scale-to-x "$WIDTH" -scale-to-y -1 "$f" "${out%.jpg}"
    echo "  $out  <-  $(basename "$f")"
    i=$((i + 1))
  done < <(find "$1" -maxdepth 1 -name '*.pdf' | sort)
else
  pdftoppm -jpeg -jpegopt quality=95 -singlefile -scale-to-x "$WIDTH" -scale-to-y -1 "$1" "${2%.jpg}"
  echo "  $2  <-  $(basename "$1")"
fi
