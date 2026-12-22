---
name: baize-wechat-ops
description: 复旦白泽战队公众号运营与排版全流程技能，覆盖选题体例判定、标题摘要与封面包装、文案审校、HTML 排版、发布终检与推文复盘归档。当用户要求「排版公众号文章」「做成公众号推送」「按白泽风格排版」「套成果分享/研究分享/参会特辑/活动回顾/人物访谈/年终总结模板」「写标题摘要」「审校文案」「做发布前体检」「补齐署名、免责声明或文末导流」，或提供了文案 + 图片素材 / 论文源码包需要转成公众号图文时使用。历史文章语料持久化在 corpus/。
agent_created: true
---

# 白泽公众号运营与排版

把「文案 + 素材」推进到「可直接粘贴公众号后台的 HTML 稿 + 配图包 + 建议清单」，并支持审校、发布终检与复盘归档。基于 2018–2026 年历史推文语料（`corpus/`）与现行模板沉淀。

## 不可妥协的红线

1. **正文一字不改。** 文案问题、笔误、宣传性表述一律单独列「建议清单」，由运营者决定是否落地；用户明确要求补充的内容除外，补完须贴回原文确认。
2. **文末口径现行化。** 导流固定「公众号、小红书搜索：复旦白泽战队也能找到我们哦~」，禁用旧「知乎、微博」；免责声明用 `00-brand-and-redlines.md` 逐字版本；转载站附加声明不得抄入。
3. **表格一律渲染成图片。** 正文禁止 HTML `<table>`；图注只标出处，不解释符号、不加限定语。
4. **不用花哨符号与旧版式。** 禁 `·` `×` `／` `＋` `○` 堆砌与 `Part.1` / `一、二、三` / `○ XXX ○`；章节统一 `chip("01", ...)`。
5. **只写可核实事实。** 机构/导师/作者介绍不编造分工，不主动补「国内唯一」「大满贯」等宣传词。

## 渐进式披露路由表

**只在需要时读取对应文件，不要一次性全读。**

| 环节 / 触发问题 | 读取 | 使用 |
|---|---|---|
| 品牌事实、现行文案、禁用词、红线细则 | `references/00-brand-and-redlines.md` | — |
| 判栏目、选正文骨架、查历史同类写法 | `references/01-brief-and-patterns.md` | `corpus/CATALOG.md`、`corpus/INDEX.md` |
| 起标题、写摘要、定封面 | `references/02-packaging.md` | `baize_kit.build_page()` 字数提示 |
| 审校文案、一致性、数字口径、去 AI 味 | `references/03-review-checklist.md` | `scripts/check_article.py` |
| 取颜色字号、组件规格、秀米兼容、表格图 | `references/04-style-spec.md` | `scripts/baize_kit.py` |
| 查历史 UI 样式、配色演变、增补样式/语料样本 | `corpus/_ui-archive/INDEX.md` | `scripts/extract_wx_ui.py`、`scripts/harvest_corpus.py` |
| 排查异常（秀米、乱码、图片丢失、粘贴） | `references/05-pitfalls.md` | — |
| 发布前终检、推文复盘归档 | `references/06-publish-qa.md` | `scripts/check_article.py` |
| 现成可粘贴的文末片段 | `assets/footer-snippet.html`、`assets/disclaimer-snippet.html` | — |

## 标准工作流

### 0. 判栏目与核对事实
读 `01-brief-and-patterns.md`，按文案确定栏目与骨架；需要类比时按 `corpus/INDEX.md` 打开 1–2 篇同类历史稿。**先查红线（00）**。

### 1. 盘点输入
确认文案（Markdown / Word / 纯文本）、图片素材（散图或论文源码包 `figures/`）、表格数据。拿到源码包先找矢量 PDF，优先从源图渲染。

### 2. 渲染配图与表格图
```bash
scripts/render_figure.sh figures/ out/ 2400     # 矢量 PDF → 2400px JPEG，批量按 01.jpg 排序
python3 - <<'PY'                                # 表格先生成 HTML，再转 1500px @4x PNG
import sys; sys.path.insert(0, "<skill>/scripts")
from baize_kit import table_html
open("tables/t1.html", "w", encoding="utf-8").write(table_html(head, rows, widths))
PY
python3 scripts/render_table.py tables/t1.html table_img/t1.png
```
渲染后逐张看图核对内容与文案；表格行数超过 16 行先拆表。

### 3. 拼装 HTML
用 `scripts/baize_kit.py` 的组件拼 `parts`（**全部默认 `table-cell` 布局，兼容秀米**），文末一律走 `standard_tail()`：
```python
import sys; sys.path.insert(0, "<skill>/scripts")
from baize_kit import *

parts = [lead_header("导言"), p("正文……" + b("强调")),
         chip("01", "章节标题"), figure("out/01.jpg", "图注只标出处"),
         table_img("table_img/t1.png", "各模型得分（论文 Table 2）")]
parts.append(standard_tail(
    links=[("📄 论文链接：", ["https://..."])],
    disclaimer_text="standard",   # 攻击方法/漏洞细节用标准声明；纯活动稿传 None
    team=("作者介绍", ["段落1", "段落2"]),
    fields=[("供稿", None), ("排版", None), ("责编", None), ("审核", None)],
))
open("公众号排版稿.html", "w", encoding="utf-8").write(
    build_page(parts, TITLE, DIGEST, title_short=TITLE_SHORT))
```
`build_page()` 自带「一键复制全文 / 手机桌面切换 / 标题摘要字数检查」工具条；`signature` 值为 `None` 时渲染红色 `【待填】`，须列入建议清单。

### 4. 一键体检与逐段目检
```bash
python3 scripts/check_article.py 公众号排版稿.html --source 原稿.md --tables-dir tables/
```
检查标题/摘要/数字组数/Markdown 残留/flex 与 `<td>` 粗线反模式/花哨符号（含 `tables/*.html`）/文末口径/正文逐字比对；**只出报告，不改稿**。再用无头 Chrome 按 375px 手机宽整页截图目检：
```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
  --user-data-dir=/tmp/chr-prof --window-size=400,16000 \
  --screenshot=/tmp/full.png --virtual-time-budget=9000 "file://$PWD/公众号排版稿.html"
```
表格图文字烤在 PNG 里，排查时 grep `tables/*.html` 源文件，不要只查文章 HTML。

### 5. 打包交付
```bash
python3 scripts/pack_images.py images/ 配图.zip   # UTF-8 文件名，Windows 不乱码
```
图片按正文顺序命名（`01_概览.jpg`…）后打包。交付三件：**HTML 预览页 + 配图 zip + 建议清单**（正文问题、待填项、待确认项）；需要发布时按 `06-publish-qa.md` 终检并归档复盘。

## 常见请求速查

| 成员提出… | 执行路径 |
|---|---|
| 「把这份文案排成公众号」 | 0 → 1 → 2 → 3 → 4 → 5，交付三件套 |
| 「只帮我起标题和摘要」 | 读 `02-packaging.md`，输出候选，不动正文、不排版 |
| 「审校一下，别改正文」 | 读 `03-review-checklist.md` + `check_article.py`，只出建议清单 |
| 「按参会特辑 / 人物访谈套个骨架」 | 读 `01-brief-and-patterns.md` + `corpus/` 同类样稿 |
| 「发布前过一遍」 | 读 `06-publish-qa.md` + `check_article.py`，逐项打勾 |
| 「推文发完了，归档复盘」 | 按 `06-publish-qa.md` 第三节模板存入 `corpus/_reviews/` |

## 团队协作约定

- **供稿**：交付纯文案、素材清单与原始数字/论文链接，不改排版稿。
- **排版**：执行 0–5，交付 HTML 预览页 + 配图 zip + 建议清单，不擅改正文。
- **责编**：按 `02` / `03` 复核标题摘要、口径与建议清单，决定哪些建议落地。
- **审核**：按 `06` 终检后群发，发布后 3–7 天内补复盘归档。
- 任何口径或组件变更走下方维护流程，不私改个人副本。

## 语料库与团队维护

- `corpus/` 按年份保存 2018–2026 历史推文（33 篇），每篇带 YAML 元数据（栏目、日期、来源、`completeness`）；`corpus/CATALOG.md` 是全量目录，`corpus/INDEX.md` 是精校样稿索引与口径演变对照。
- 新增语料：优先把微信原文/转载页 URL 列表交给 `scripts/harvest_corpus.py --urls ... --catalog` 批量清洗归档；手动新增则在该年份目录建 `YYYY-MM-DD_栏目_短标题.md` 并填元数据。只存可核实内容，转载站 AI 摘要/免责声明/广告/OCR 噪声剔除。
- 口径变更（如导流渠道、免责声明、栏目调整）：改 `references/00-brand-and-redlines.md` 与 `scripts/baize_kit.py` 中对应常量，并在 `corpus/INDEX.md` 记一条变更说明，避免各成员各自为政。
- 新增栏目或组件：更新 `01-brief-and-patterns.md` / `04-style-spec.md` 与 `baize_kit.py`，保持 SKILL.md 仍是轻量路由，不堆细节。
- 新增 UI 样式样本：用 `scripts/extract_wx_ui.py` 从微信原文提取 `js_content` inline CSS，归档到 `corpus/_ui-archive/YYYY/` 并更新 `tokens.json` 与 `INDEX.md`；改现行视觉体系须先留存旧基准样本。

## 资源索引

- `scripts/baize_kit.py` — 组件库（含 table-cell 秀米兼容组件、`standard_tail()`、字数/数字密度提示）
- `scripts/check_article.py` — 一键体检（输出报告，不改稿）
- `scripts/extract_wx_ui.py` — 从微信原文 HTML 提取真实 UI 样式并归档
- `scripts/harvest_corpus.py` — 从微信原文/转载页批量清洗归档文字语料并重建 `CATALOG.md`
- `scripts/render_figure.sh` / `render_table.py` / `pack_images.py` — 配图、表格图、打包
- `references/00`–`06` — 品牌红线、体例、包装、审校、样式、踩坑、发布 QA
- `assets/` — 可复用文末 HTML 片段；队徽、标准头图/尾图、封面参考待团队补入
- `corpus/` — 33 篇历史推文文字语料 + `CATALOG.md`（全量目录）+ `INDEX.md`（精校与口径演变）
- `corpus/_ui-archive/` — 18 篇微信原文真实 UI 样式样本 + `tokens.json` + `INDEX.md`（现行规范基准与历年配色演变）
