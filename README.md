# whitzard-editorial

复旦白泽（Whitzard）战队多平台内容运营与排版技能库，采用渐进披露的 Skill 结构，用于统一维护品牌规范、体例、排版脚本与历史语料，并按平台持续扩展（微信公众号、小红书等）。

## 目录结构

- `baize-wechat-ops/`：微信公众号运营与排版统一 Skill（默认使用微信原生 `display: flex` 组件、支持 `swipe_gallery()` 多图横向滑动相册，配套 `audit_metadata()` 与 `check_article.py --source` 一键体检）
  - `SKILL.md`：总控入口与常用流程
  - `references/`：品牌红线、栏目体例、包装规范、审稿清单、视觉令牌与编辑器兼容规范、踩坑与发布复盘
  - `scripts/`：组件库 `baize_kit.py`、一键体检 `check_article.py`、图表/表格渲染与打包脚本
  - `assets/`：免责声明与文末导流 HTML 片段
  - `corpus/`：历史推文语料与 `_ui-archive/` 真实 `js_content` 样本（仅供体例对照与事实核查）

## 快速安装

本仓库已公开，可通过 Skills CLI 直接安装：

```bash
npx skills add lsq0713/whitzard-editorial --skill baize-wechat-ops
```

或手动克隆后将 `baize-wechat-ops/` 复制/软链到对应 AI Agent 的 skills 目录（如 `~/.agents/skills/`、`~/.claude/skills/`、`~/.workbuddy/skills/`）：

```bash
git clone https://github.com/lsq0713/whitzard-editorial.git
```

## 后续扩展规划

新增平台（如小红书文案/封面规范、知乎/B站动态等）可作为同级目录并列维护，共享品牌红线与核查规范。

## 使用说明

本仓库已公开开源，欢迎参考复用 Skill 目录结构、微信公众号排版组件与自动化核查脚本；仓库内 `references/` 与 `corpus/` 中包含复旦白泽战队品牌规范及历史文章语料，仅供体例对照与排版参考，请勿冒用战队名义发布内容或直接复制历史文章段落充当新稿正文。
