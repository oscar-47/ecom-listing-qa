# ecom-listing-qa（全球 26 大电商平台商品图合规体检 Skill & CLI）

[English README](./README.md)

**免费、开源、纯本地运行的电商商品图合规体检 Agent Skill 与 Python 命令行工具。**

零 API Key、零图片上传、零第三方依赖（仅需 Python 3 标准库），上架 **淘宝、天猫、京东、拼多多、抖音电商、小红书、1688、亚马逊、Shopify、TikTok Shop、Temu、Coupang、Gmarket、乐天、Shopee、Lazada** 等 26 个平台前一键排查踩坑点：

- **纯白底 `#FFFFFF` 像素级核验**：精准揪出 `#F8F8F8` 假白/浅灰边、透明 PNG 抠图边（亚马逊/京东主图拒审重灾区）。
- **主体占比测算**：自动计算商品主体边界占比，对照亚马逊 85% 主图占比规范给出裁切建议。
- **分辨率与放大线检查**：校验最短边下限、1000px/1600px 放大线、长宽比上限。
- **体积红线拦截**：自动卡控 **京东 ≤ 500KB**、**Gmarket ≤ 1024KB**、淘宝/拼多多 ≤ 3MB 等平台硬限制。
- **详情页长图切片体检**：对照淘宝/拼多多/京东无线 750px（PC 790px）、Coupang 780px、Gmarket 860px 宽度，检测超高切片并提醒均衡 `<25%` 尾端短条。
- **套图槽位完整性自检**：扫描商品图文件夹是否补齐白底主图、场景图、卖点信息图、尺寸参数图、细节特写、对比图与配件包装图。

---

## 快速使用

```bash
# 查看全部 26 个电商平台规格代码
python3 skills/ecom-listing-qa/scripts/audit_listing.py --list-platforms

# 体检亚马逊商品套图文件夹，并输出 Markdown + JSON 报告
python3 skills/ecom-listing-qa/scripts/audit_listing.py ./images --platform amazon --md listing-qa/report.md --json listing-qa/report.json

# 单张检测京东主图（严格校验 <=500KB + 纯白底）
python3 skills/ecom-listing-qa/scripts/audit_listing.py ./hero.png --platform jd --hero

# 体检淘宝无线端详情页长图（750px 宽 + 切片高度 + 尾条均衡建议）
python3 skills/ecom-listing-qa/scripts/audit_listing.py ./detail.png --platform taobao --mode detail
```

在 **Claude Code** 中一键安装为 Skill：

```bash
claude plugin marketplace add oscar-47/ecom-listing-qa
claude plugin install ecom-listing-qa@shopix
```

在 **Codex / Cursor / OpenClaw / Antigravity** 中使用：克隆本仓库并让 Agent 按 [`skills/ecom-listing-qa/SKILL.md`](./skills/ecom-listing-qa/SKILL.md) 执行即可。

---

## 配套知识库（2026 平台规格速查）

- [`knowledge/china-marketplaces-2026-specs.md`](./knowledge/china-marketplaces-2026-specs.md) — 淘宝、天猫、京东（500KB 红线）、拼多多、抖音电商、小红书、1688
- [`knowledge/amazon-2026-specs.md`](./knowledge/amazon-2026-specs.md) — Amazon、Walmart、Shopify、TikTok Shop、Etsy、eBay、Temu
- [`knowledge/asia-global-marketplaces-2026-specs.md`](./knowledge/asia-global-marketplaces-2026-specs.md) — Coupang（780px）、Gmarket（860px/1MB）、Naver、乐天（文字 ≤20%）、Shopee、Lazada

---

## 说明与可选网页/MCP 工具

本开源项目由 **[Shopix AI（电商生图工作台）](https://shopixai.cn)**（国际站：[shopix-ai.company](https://shopix-ai.company)）以 MIT 协议维护，所有离线检测功能无需账号即可独立运行。

如果你更习惯网页点选操作（同样纯浏览器本地运行、免登录），或需要直接让 AI 生成合规白底主图、场景图、整套详情页与商品视频：
- **免登录网页工具箱**：[电商白底主图体检](https://shopixai.cn/zh/tools/white-background-checker) · [详情页长图切片](https://shopixai.cn/zh/tools/detail-page-slicer) · [多平台批量裁图](https://shopixai.cn/zh/tools/ecommerce-image-resizer) · [亚马逊 7 图自检](https://shopixai.cn/zh/tools/amazon-listing-checker)
- **远程 MCP Server**：`https://shopix-ai.company/api/mcp`（[配置说明](https://github.com/oscar-47/shopix-ai-mcp)）
