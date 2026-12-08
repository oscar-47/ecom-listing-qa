# ecom-listing-qa

[中文说明 (README-ZH.md)](./README-ZH.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-black.svg)](./LICENSE)
[![Python 3 stdlib](https://img.shields.io/badge/Python-3.10%2B%20stdlib-blue.svg)](#cli-usage)
[![Marketplaces](https://img.shields.io/badge/Marketplaces-26%20Global%20Specs-green.svg)](#26-supported-marketplaces)

**Free, offline, zero-dependency Agent Skill & Python CLI to audit ecommerce product photos and listing sets against 26 global marketplace image specifications.**

Before you upload to **Amazon, Shopify, TikTok Shop, Walmart, Etsy, Taobao, Tmall, JD, Pinduoduo, Douyin, Coupang, Gmarket, Naver, Rakuten, Shopee, or Lazada**, catch the issues that suppress listings or tank conversion:

- **Pure-white `#FFFFFF` hero verification** — flags `#F8F8F8` off-white gray edges and transparent PNG borders that trigger Amazon/Walmart/JD rejections.
- **Subject fill ratio check** — measures product bounding-box coverage against Amazon's ~85% main-image rule.
- **Resolution & zoom thresholds** — verifies minimum short edge (`500px`+), zoom threshold (`1000px` / `1600px`), max long edge (`10000px`), and max aspect ratio (`5:1`).
- **Hard file-size caps** — catches platform-specific ceilings like **JD <= 500 KB** and **Gmarket <= 1,024 KB**.
- **Long detail-page slice checks** — validates platform widths (`750px` / `790px` / `780px` / `860px`) and flags `<25%` orphan tail slices.
- **7-slot listing coverage audit** — checks whether a listing folder covers hero, lifestyle, infographic, dimensions, detail, comparison, and packaging slots.

No API keys. No image uploads. Runs 100% locally on Python 3 standard library. MIT licensed.

---

## Install as an Agent Skill

### Claude Code

```bash
claude plugin marketplace add oscar-47/ecom-listing-qa
claude plugin install ecom-listing-qa@shopix
```

Then ask your agent: `"Audit ./my-amazon-images for Amazon listing compliance using ecom-listing-qa"`.

### Codex / Cursor / OpenClaw / Antigravity

Clone the repo and point your agent to [`skills/ecom-listing-qa/SKILL.md`](./skills/ecom-listing-qa/SKILL.md).

---

## CLI Usage

```bash
# List all 26 supported marketplaces
python3 skills/ecom-listing-qa/scripts/audit_listing.py --list-platforms

# Audit a folder of Amazon listing images and export JSON + Markdown reports
python3 skills/ecom-listing-qa/scripts/audit_listing.py ./listing-images --platform amazon --json listing-qa/report.json --md listing-qa/report.md

# Audit a single hero image for JD's strict 500KB + pure-white rules
python3 skills/ecom-listing-qa/scripts/audit_listing.py ./hero.png --platform jd --hero

# Audit a Taobao mobile detail-page long image (750px width & slice heights)
python3 skills/ecom-listing-qa/scripts/audit_listing.py ./detail.png --platform taobao --mode detail
```

Run the zero-dependency unit test suite:

```bash
python3 -I skills/ecom-listing-qa/scripts/tests/test_audit_listing.py -v
```

*Note on pixel inspection*: PNG files are decoded natively with Python's standard library (`zlib` + `struct`, supporting all 5 PNG scanline filters). JPEG and WebP dimensions, ratios, and file sizes are parsed natively; installing optional `Pillow` enables pixel-level `#FFFFFF` and subject-fill inspection for JPEG/WebP as well.

---

## 26 Supported Marketplaces

| Region | Platforms |
| --- | --- |
| **Global / North America / EU** | `amazon`, `shopify`, `tiktok_shop`, `walmart`, `etsy`, `ebay`, `temu`, `aliexpress`, `mercado_libre`, `shein`, `zalando` |
| **China Domestic** | `taobao`, `tmall`, `jd`, `pinduoduo`, `douyin_ecom`, `xiaohongshu_shop`, `alibaba_1688` |
| **Korea / Japan / SEA** | `coupang`, `gmarket`, `naver_smartstore`, `rakuten`, `yahoo_shopping_jp`, `qoo10`, `shopee`, `lazada` |

Full verified specification tables live in [`knowledge/`](./knowledge/):
- [`knowledge/amazon-2026-specs.md`](./knowledge/amazon-2026-specs.md) — Amazon, Walmart, Shopify, TikTok Shop, Etsy, eBay, Temu
- [`knowledge/china-marketplaces-2026-specs.md`](./knowledge/china-marketplaces-2026-specs.md) — Taobao, Tmall, JD (500KB rule), Pinduoduo, Douyin, Xiaohongshu, 1688
- [`knowledge/asia-global-marketplaces-2026-specs.md`](./knowledge/asia-global-marketplaces-2026-specs.md) — Coupang (780px), Gmarket (860px / 1MB), Naver, Rakuten (<=20% text rule), Shopee, Lazada

---

## Browser Tools & MCP Integration (Disclosure)

This open-source skill is maintained by **[Shopix AI](https://shopix-ai.company)** (China: [shopixai.cn](https://shopixai.cn)) — an ecommerce product visual suite (**not** affiliated with the `shopixai.com` Shopify visual-search app). Every check in this repository runs offline with zero account required.

If you prefer a visual browser interface (still 100% local canvas, no login) or want your AI agent to generate compliant hero shots, lifestyle scenes, detail pages, and product videos automatically:
- **Free browser tools (no login)**: [White-Background Checker](https://shopix-ai.company/en/tools/white-background-checker) · [Amazon 7-Slot Checker](https://shopix-ai.company/en/tools/amazon-listing-checker) · [Detail-Page Slicer](https://shopix-ai.company/en/tools/detail-page-slicer) · [Batch Resizer](https://shopix-ai.company/en/tools/ecommerce-image-resizer)
- **Remote MCP Server**: `https://shopix-ai.company/api/mcp` ([GitHub manifest](https://github.com/oscar-47/shopix-ai-mcp) · [Official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers?search=shopix) · [Glama Grade A Connector](https://glama.ai/mcp/connectors/io.github.oscar-47/shopix-ai))

## Contributing

Found a marketplace rule update (e.g., new file-size ceiling or slice width)? Open an issue or PR updating `skills/ecom-listing-qa/scripts/marketplace_specs.json` and the corresponding doc in `knowledge/`.

## License

MIT
