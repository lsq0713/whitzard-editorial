# 04 · 现行视觉令牌、组件规格与秀米兼容

数值均从白泽现行模板实测，**不要凭感觉改**；组件实现在 `scripts/baize_kit.py`，本文档用于对照取值与排查渲染差异。

## 一、设计令牌

| 常量 | 值 | 用途 |
|---|---|---|
| `NAVY` | `rgb(2, 21, 89)` | 主色：章节编号块、标题条文字、表头、强调块前缀、团队框标题 |
| `LBLUE` | `rgb(232, 240, 246)` | 章节标题条底色 |
| `BLUE` | `rgb(95, 156, 239)` | 左边框强调块（默认） |
| `ORANGE` | `rgb(249, 110, 87)` | 左边框强调块（警示/次要） |
| `RED` | `rgb(209, 36, 7)` | 章节内小标题、`【待填】` 标记 |
| `BODY` | `rgb(62, 62, 62)` | 正文 |
| `CAP` | `rgb(160, 160, 160)` | 图注 |
| `PANEL` | `rgb(234, 244, 251)` | 浅蓝面板：链接区、表格高亮行 |
| `LINEBLUE` | `rgb(84, 183, 255)` | 导言小节头分隔线 |
| `TAN` | `rgb(218, 194, 171)` | 免责声明分隔线 |
| `GRAY` | `rgb(96, 95, 96)` | 次要文字：免责声明、研究团队框 |
| `META` | `rgba(127, 127, 127, 0.94)` | 署名栏 |
| `HAIR` | `rgb(230, 230, 230)` | 表格行分隔线 |
| `GROUPBG` | `rgb(246, 246, 246)` | 表格分组标题行底色 |

**主色只有一个**：`NAVY`。红色只用于小标题与待填标记，不做装饰。

## 二、全局排版

- 正文容器 `max-width: 677px`，`padding: 20px 16px`
- 正文 `16px` / 行高 `1.8` / `letter-spacing: 0.5px` / 两端对齐 / `word-break: break-word`
- 段间距 `margin: 0 0 16px`，不用首行缩进
- 字体栈：`-apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", Arial, sans-serif`

## 三、组件参数

| 组件 | 关键参数 |
|---|---|
| `chip(num, title)` | 容器 `margin: 34px 0 18px`，`table-cell` 底对齐；编号块 `NAVY` 白字 `19px bold` `padding: 6px 14px` 圆角 `21px 0 21px 0`；黑点 `7×7px` 居中 `<td>` + `&nbsp;`（无负边距）；标题条 `LBLUE` `NAVY` 字 `19px bold` `padding: 9px 19px`。`num` 传 `"01"`，传 `"1"` 自动补零 |
| `lead_header(text)` | `19px bold NAVY` + 右侧内嵌 `1px` `LINEBLUE` 细线（标题右 `padding: 10px`），容器 `margin: 30px 0 16px` |
| `subhead(text)` | `18px bold RED`，行高 `1.6`，`margin: 28px 0 14px` |
| `callout(inner, color)` / `label_callout` | `border-left: 3px solid <color>`，`padding: 10px 12px`，`margin: 14px 0`；语义：BLUE 默认、ORANGE 风险、NAVY 并列定义 |
| `num_item(n, label, text)` | `table-layout: auto`；编号列 `width: 1%; white-space: nowrap; padding-right: 10px`、正文列 `width: 99%`；深蓝圆角方块 `26×26px` 白字 `14px bold` `border-radius: 6px` `letter-spacing: 0px` + 右侧文字，`margin: 14px 0` |
| `figure(path, caption)` / `table_img` | 图 `width:100%` 居中；插图 `border-radius: 4px`，表格图无圆角；图注 `12px CAP` 居中行高 `1.7`，`margin: 8px 0 24px` |
| `link_panel(items)` | `PANEL` 底 `padding: 18px 20px` `margin: 22px 0`；标题 `15px bold NAVY`；URL `12px break-all` 单独成行 |
| `divider(glyph, color)` | 细线 + 字符（`13px`）+ 细线；免责声明 `◆` + `TAN`，导流 `\ | \| /` + 纯黑 |
| `disclaimer(title, body)` | `divider("◆", TAN)` + 居中标题 `15px bold rgb(66,66,66)` + `13px` 行高 `1.9` `GRAY` 两端对齐 |
| `team_box(title, paragraphs)` | `1px solid GRAY` + `rgb(255,251,251)` 底 `padding: 20px` `margin: 24px 0`；标题 `16px bold NAVY` 居中；段落 `14px GRAY` 行高 `1.8`，最后一段 `13px` |
| `signature(fields)` | 右对齐 `12px` 行高 `2.2` `META`；`None` 渲染红色 `【待填】` |
| `footer(name, slogan, cta_lines)` | 黑色分隔线 + 队名 `14px bold` + 口号 `13px` + 关注引导 `12px` 居中 |

## 四、秀米兼容：默认 table-cell 组件

公众号后台若经秀米二次编辑，`display: flex` / `grid`、`position`、`class` 常被过滤或错位。**现行 `baize_kit.py` 所有布局组件已默认采用内联样式 + `<table><tr><td>` 布局**（无 flex/grid），`*_cell()` 与标准函数完全一致，作为别名保留：

| 标准组件 | 等价别名 | 关键兼容实现 |
|---|---|---|
| `chip()` | `chip_cell()` | 编号列 `table-layout:auto` + `width:1%;white-space:nowrap`；黑点居中 `<td>` + `&nbsp;`（无负边距） |
| `lead_header()` | `lead_header_cell()` | 标题列 `width:1%;white-space:nowrap`；细线用 `<td>` 内嵌 `1px` `<section>&nbsp;</section>` |
| `num_item()` | `num_item_cell()` | 必须用 `table-layout:auto` + 编号列 `width:1%;white-space:nowrap;padding-right:10px` + 正文列 `width:99%`（禁用 `table-layout:fixed`，防公众号编辑器 50%/50% 对半拆列）；数字块重置 `letter-spacing:0px;text-indent:0px` |
| `divider()` | `divider_cell()` | 左右各 `46%` 细线用内嵌 `1px` `<section>&nbsp;</section>`，避免 `<td>` 被文字撑成粗色块 |
| `footer()` | `footer_cell()` | 与 `assets/footer-snippet.html` 一致 |
| `disclaimer()` | `disclaimer_cell()` | 与 `assets/disclaimer-snippet.html` 一致 |

调用 `standard_tail()` 默认即输出兼容版文末模块（保留 `compat` 参数以兼容旧脚本）。表格图渲染仍用 `render_table.py`（PNG 不受秀米影响）。`check_article.py` 会扫描正文里的 `display:flex` / `display:grid` 以及 `<td>` 直接写 `height:1px` + `background-color` 的反模式。

## 五、表格图规范

**表格一律渲染成图片，不在正文用 HTML `<table>` 承载数据。**

- `375px` 容器 × `--force-device-scale-factor=4` → `1500px` 宽 PNG，`render_table.py` 先测真实高度再截图，底部不留白。
- 紧凑档位（16 行实测可用）：表头 `NAVY` 白字 `11px bold` `padding: 5px 2px` 单行；首列 `10.5px` 左对齐 `padding: 4px 5px`；数值列 `11px` 居中 `padding: 4px 2px`；行高 `1.3` + `1px solid HAIR`；分组行 `GROUPBG` `10px bold NAVY`；高亮行 `PANEL` + `NAVY` 字；`table-layout: fixed` + 显式列宽百分比。
- **高度上限**：16 行在 375px 正文宽下约 440px，再长就拆表，不继续缩字号。

## 六、文末装配顺序

`standard_tail()` 固定顺序，不颠倒：

1. `link_panel` 链接面板
2. `disclaimer` 免责声明（`"standard"` 用逐字口径）
3. `team_box` 作者介绍 / 研究团队框
4. `signature` 署名栏
5. `footer` 团队导流

## 七、历史版式映射与 UI 待办

| 历史写法 | 现行组件 |
|---|---|
| `一、二、三` / `PART.1` / `Part.1 速览` | `chip("01", "标题")` |
| 「导言」「写在最后」「白泽寄语」 | `lead_header(...)` |
| 章节内 `(1)` `(2)` | `subhead(...)` |
| 提示/注意事项/风险警示 | `callout()` BLUE / ORANGE |
| 并列步骤或建议 | `num_item(...)` |
| `○ XXX ○`、`Part.X`、emoji 堆叠 | 不使用 |

**历史 UI 实测档案**：`corpus/_ui-archive/` 保存 18 篇 2018–2026 微信原文 `js_content` 的真实 inline CSS（可直接浏览器打开看版式），`tokens.json` 为全量令牌统计。本文件令牌的实测基准样本是 `2026-09-16 AI手机安全实测`（集中命中 NAVY `#021559`、LBLUE `#e8f0f6`、BLUE `#5f9cef`、RED `#d12407`、TAN `#dac2ab` 等）；历年配色演变与采集方法见 `corpus/_ui-archive/INDEX.md`。

**UI 扩展待办（backlog，尚未实现，勿在稿件中假设已有）**：`event_banner()` 活动/参会头图卡、`info_card()` 时间地点嘉宾信息卡、`qa_block()` 访谈问答块、`stat_block()` 年度数据块。落地时在此表与 `baize_kit.py` 同步登记，设计依据可从 `_ui-archive/` 的年度报告、访谈、课程分享样本中提取。
