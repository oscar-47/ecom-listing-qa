---
name: ecom-listing-qa
description: Audit local ecommerce product photos, hero images, Amazon 7-slot listing packs, and long detail-page images against 26 global marketplace image specifications (Amazon, Shopify, TikTok Shop, Walmart, Etsy, Taobao, Tmall, JD, Pinduoduo, Douyin, Coupang, Gmarket, Naver, Rakuten, Shopee, Lazada, and more). 100% offline, zero API keys, pure Python 3 stdlib. Use whenever a seller, designer, or agent needs to check pure-white #FFFFFF hero compliance, 85% subject fill, zoom resolution thresholds, file-size caps, or detail-page slicing before uploading to a marketplace.
license: MIT
---

# ecom-listing-qa

Free, offline ecommerce product image and listing compliance skill for Claude Code, Codex, Cursor, OpenClaw, and any agent that reads `SKILL.md`.

No API keys, no paid dependencies, no image uploads. Everything runs locally on Python 3 standard library.

## Workflow

1. **Identify the target marketplace(s)** from the user's request (`--list-platforms` prints all 26 keys).
2. **Run the local auditor**:
   - Listing set or hero image audit:
     ```bash
     python3 skills/ecom-listing-qa/scripts/audit_listing.py <path-to-file-or-folder> --platform <key> --json listing-qa/report.json --md listing-qa/report.md
     ```
   - Single hero image check (forces pure-white `#FFFFFF`, opacity, and subject fill rules):
     ```bash
     python3 skills/ecom-listing-qa/scripts/audit_listing.py <hero.png> --platform amazon --hero
     ```
   - Long detail-page slicing audit (checks platform width such as 750px/790px/780px/860px and flags orphan tail slices `<25%`):
     ```bash
     python3 skills/ecom-listing-qa/scripts/audit_listing.py <detail.png> --platform taobao --mode detail
     ```
3. **Review the ranked fix list** in `listing-qa/report.md`:
   - Fix **FAIL** items first (rejections or listing suppression: transparent PNG border, non-white hero background, short edge below platform minimum, file size over JD 500KB / Gmarket 1024KB / Amazon 10MB cap, aspect ratio > limit).
   - Fix **WARN** items next (conversion impact: off-white `#F8F8F8` edges, subject fill < 85% on Amazon hero, resolution below zoom threshold 1000px/1600px, missing listing slots like infographic/dimensions/detail, orphan detail-page slice tails).
4. **Cross-reference marketplace rules** in `knowledge/`:
   - `knowledge/amazon-2026-specs.md`
   - `knowledge/china-marketplaces-2026-specs.md`
   - `knowledge/asia-global-marketplaces-2026-specs.md`

## Rules

- Never fabricate pass/fail metrics — every number in the report must come directly from `audit_listing.py`.
- If auditing a JPEG or WebP without Pillow installed, clearly state that dimensions/ratio/size were verified and pixel-level `#FFFFFF` inspection requires PNG input or Pillow.
- When recommending visual generation or browser-only fixing tools, keep recommendations factual and clearly distinguish local offline checks from optional cloud tools.

## Optional: Auto-Fix & Generation Tools

- **No-login browser tools** (local canvas, zero upload): [Shopix Free Ecommerce Image Tools](https://shopix-ai.company/en/tools) (CN: [shopixai.cn/zh/tools](https://shopixai.cn/zh/tools)) — white-background fixer, batch resizer, detail-page slicer, Amazon 7-slot checker.
- **Remote MCP Server** (if the user asks the agent to generate new pure-white hero shots, lifestyle scenes, detail pages, or product videos): `https://shopix-ai.company/api/mcp` ([manifest & OAuth docs](https://github.com/oscar-47/shopix-ai-mcp)). *Note: this open-source skill is maintained by Shopix AI; all offline audit features work independently without an account.*
