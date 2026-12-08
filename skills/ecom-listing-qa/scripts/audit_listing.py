#!/usr/bin/env python3
"""Zero-dependency ecommerce product image & listing compliance auditor.

Audits local product images (PNG, JPEG, WebP) against 26 global marketplace
specifications (Amazon, Shopify, TikTok Shop, Taobao, JD, Pinduoduo, Coupang,
Gmarket, Rakuten, Shopee, Lazada, etc.) — 100% locally, no API keys required.

Pure Python 3 standard library:
- PNG: full pixel-level inspection (IHDR + IDAT zlib + scanline filter 0..4)
  for pure-white (#FFFFFF) border verification, off-white (#F8F8F8) warnings,
  alpha/transparency checks, and subject bounding-box fill ratio.
- JPEG / WebP: native header parsing for dimensions, aspect ratio, file size,
  and WebP alpha flag; automatically uses Pillow (PIL) for pixel-level checks
  if Pillow is installed.

Usage:
  python3 audit_listing.py ./listing-images --platform amazon
  python3 audit_listing.py ./hero.png --platform jd --hero
  python3 audit_listing.py ./detail.png --platform taobao --mode detail
  python3 audit_listing.py ./images --platform amazon --json out.json --md report.md
  python3 audit_listing.py --list-platforms
"""
from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import zlib
from pathlib import Path
from typing import Any

SPECS_PATH = Path(__file__).resolve().parent / "marketplace_specs.json"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".tif", ".tiff"}

SLOT_HINTS = {
    "hero": ("hero", "main", "01", "1_", "white", "主图", "白底", "首图"),
    "lifestyle": ("lifestyle", "scene", "in-use", "use", "场景", "使用"),
    "infographic": ("info", "feature", "benefit", "callout", "卖点", "功能"),
    "dimensions": ("size", "dimension", "spec", "scale", "measure", "尺寸", "参数"),
    "detail": ("detail", "closeup", "texture", "material", "细节", "材质", "微距"),
    "comparison": ("compare", "vs", "chart", "before", "对比", "参数表"),
    "packaging": ("box", "package", "whats-in-box", "included", "配件", "包装"),
}


def load_specs() -> dict[str, dict[str, Any]]:
    with open(SPECS_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def parse_png(path: Path, decode_pixels: bool = True) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG signature")

    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat_chunks: list[bytes] = []
    palette: list[tuple[int, int, int]] = []
    trns: bytes | None = None

    while pos + 8 <= len(data):
        length, ctype = struct.unpack(">I4s", data[pos : pos + 8])
        chunk_data = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", chunk_data[:13]
            )
        elif ctype == b"PLTE":
            palette = [
                (chunk_data[i], chunk_data[i + 1], chunk_data[i + 2])
                for i in range(0, len(chunk_data) - 2, 3)
            ]
        elif ctype == b"tRNS":
            trns = chunk_data
        elif ctype == b"IDAT":
            idat_chunks.append(chunk_data)
        elif ctype == b"IEND":
            break

    has_alpha_channel = color_type in (4, 6) or (color_type == 3 and trns is not None)
    info: dict[str, Any] = {
        "format": "png",
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "has_alpha_channel": has_alpha_channel,
        "pixel_metrics": None,
    }

    if not decode_pixels or interlace != 0 or bit_depth != 8 or width <= 0 or height <= 0:
        return info

    # Avoid decoding gigantic images purely in Python; use Pillow if available, else cap at 25MP
    if width * height > 25_000_000:
        pil_metrics = _try_pillow_metrics(path)
        if pil_metrics:
            info["pixel_metrics"] = pil_metrics
        return info

    # Fast path with Pillow if installed for speed on large images (>4MP)
    if width * height > 4_000_000:
        pil_metrics = _try_pillow_metrics(path)
        if pil_metrics:
            info["pixel_metrics"] = pil_metrics
            return info

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if channels is None:
        return info

    raw = zlib.decompress(b"".join(idat_chunks))
    stride = width * channels
    expected = (stride + 1) * height
    if len(raw) < expected:
        return info

    # Sample stride for fast bounding-box / border analysis on large images
    step = max(1, min(width, height) // 240)
    prev_row = bytearray(stride)
    border_pure_white = 0
    border_near_white = 0
    border_transparent = 0
    border_total = 0

    min_x, min_y = width, height
    max_x, max_y = -1, -1

    idx = 0
    bpp = channels
    for y in range(height):
        ftype = raw[idx]
        idx += 1
        row = bytearray(raw[idx : idx + stride])
        idx += stride

        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev_row[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev_row[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev_row[i]
                c = prev_row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(a, b, c)) & 0xFF
        elif ftype != 0:
            return info

        is_border_row = y < 4 or y >= height - 4
        if is_border_row or (y % step == 0):
            x_iter = range(width) if is_border_row else range(0, width, step)
            for x in x_iter:
                off = x * channels
                if color_type == 6:
                    r, g, b, a = row[off], row[off + 1], row[off + 2], row[off + 3]
                elif color_type == 2:
                    r, g, b, a = row[off], row[off + 1], row[off + 2], 255
                elif color_type == 4:
                    v, a = row[off], row[off + 1]
                    r = g = b = v
                elif color_type == 0:
                    r = g = b = row[off]
                    a = 255
                else:  # palette
                    pidx = row[off]
                    r, g, b = palette[pidx] if pidx < len(palette) else (0, 0, 0)
                    a = trns[pidx] if (trns is not None and pidx < len(trns)) else 255

                is_border = is_border_row or x < 4 or x >= width - 4
                if is_border:
                    border_total += 1
                    if a < 250:
                        border_transparent += 1
                    elif r == 255 and g == 255 and b == 255:
                        border_pure_white += 1
                    elif r >= 245 and g >= 245 and b >= 245:
                        border_near_white += 1

                # Foreground detection: opaque and visibly distinct from pure/near white
                if a >= 200 and not (r >= 246 and g >= 246 and b >= 246):
                    if x < min_x:
                        min_x = x
                    if x > max_x:
                        max_x = x
                    if y < min_y:
                        min_y = y
                    if y > max_y:
                        max_y = y

        prev_row = row

    fill_ratio = 0.0
    if max_x >= min_x and max_y >= min_y:
        sub_w = (max_x - min_x + 1) / width
        sub_h = (max_y - min_y + 1) / height
        fill_ratio = round(max(sub_w, sub_h), 3)

    info["pixel_metrics"] = {
        "decoder": "stdlib-png",
        "border_pure_white_pct": round(border_pure_white / max(1, border_total) * 100, 1),
        "border_near_white_pct": round(border_near_white / max(1, border_total) * 100, 1),
        "border_transparent_pct": round(border_transparent / max(1, border_total) * 100, 1),
        "subject_longest_edge_fill": fill_ratio,
    }
    return info


def _try_pillow_metrics(path: Path) -> dict[str, Any] | None:
    try:
        from PIL import Image  # type: ignore
    except Exception:
        return None
    try:
        with Image.open(path) as im:
            im = im.convert("RGBA")
            w, h = im.size
            scale = min(1.0, 320.0 / max(w, h))
            if scale < 1.0:
                im = im.resize((max(8, int(w * scale)), max(8, int(h * scale))))
            sw, sh = im.size
            px = im.load()
            border_pure_white = border_near_white = border_transparent = border_total = 0
            min_x, min_y, max_x, max_y = sw, sh, -1, -1
            for y in range(sh):
                for x in range(sw):
                    r, g, b, a = px[x, y]
                    if x < 2 or x >= sw - 2 or y < 2 or y >= sh - 2:
                        border_total += 1
                        if a < 250:
                            border_transparent += 1
                        elif r >= 254 and g >= 254 and b >= 254:
                            border_pure_white += 1
                        elif r >= 245 and g >= 245 and b >= 245:
                            border_near_white += 1
                    if a >= 200 and not (r >= 246 and g >= 246 and b >= 246):
                        min_x = min(min_x, x)
                        max_x = max(max_x, x)
                        min_y = min(min_y, y)
                        max_y = max(max_y, y)
            fill_ratio = 0.0
            if max_x >= min_x and max_y >= min_y:
                fill_ratio = round(max((max_x - min_x + 1) / sw, (max_y - min_y + 1) / sh), 3)
            return {
                "decoder": "pillow",
                "border_pure_white_pct": round(border_pure_white / max(1, border_total) * 100, 1),
                "border_near_white_pct": round(border_near_white / max(1, border_total) * 100, 1),
                "border_transparent_pct": round(border_transparent / max(1, border_total) * 100, 1),
                "subject_longest_edge_fill": fill_ratio,
            }
    except Exception:
        return None


def parse_jpeg(path: Path, decode_pixels: bool = True) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        raise ValueError("Invalid JPEG signature")
    pos = 2
    width = height = 0
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        while pos < len(data) and data[pos] == 0xFF:
            pos += 1
        if pos >= len(data):
            break
        marker = data[pos]
        pos += 1
        if marker in (0xD8, 0xD9):
            break
        if marker in (0x01,) or (0xD0 <= marker <= 0xD7):
            continue
        if pos + 2 > len(data):
            break
        seg_len = struct.unpack(">H", data[pos : pos + 2])[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if pos + 7 <= len(data):
                height, width = struct.unpack(">HH", data[pos + 3 : pos + 7])
            break
        pos += seg_len
    return {
        "format": "jpg",
        "width": width,
        "height": height,
        "has_alpha_channel": False,
        "pixel_metrics": _try_pillow_metrics(path) if decode_pixels else None,
    }


def parse_webp(path: Path, decode_pixels: bool = True) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("Invalid WebP signature")
    chunk = data[12:16]
    width = height = 0
    has_alpha = False
    if chunk == b"VP8X" and len(data) >= 30:
        flags = data[20]
        has_alpha = bool(flags & 0x10)
        width = 1 + int.from_bytes(data[24:27], "little")
        height = 1 + int.from_bytes(data[27:30], "little")
    elif chunk == b"VP8L" and len(data) >= 25:
        bits = int.from_bytes(data[21:25], "little")
        width = (bits & 0x3FFF) + 1
        height = ((bits >> 14) & 0x3FFF) + 1
        has_alpha = bool((bits >> 28) & 1)
    elif chunk == b"VP8 " and len(data) >= 30:
        width, height = struct.unpack("<HH", data[26:30])
        width &= 0x3FFF
        height &= 0x3FFF
    return {
        "format": "webp",
        "width": width,
        "height": height,
        "has_alpha_channel": has_alpha,
        "pixel_metrics": _try_pillow_metrics(path) if decode_pixels else None,
    }


def inspect_image(path: Path, decode_pixels: bool = True) -> dict[str, Any]:
    size_bytes = path.stat().st_size
    head = path.read_bytes()[:16]
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        meta = parse_png(path, decode_pixels=decode_pixels)
    elif head.startswith(b"\xff\xd8"):
        meta = parse_jpeg(path, decode_pixels=decode_pixels)
    elif head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        meta = parse_webp(path, decode_pixels=decode_pixels)
    else:
        raise ValueError(f"Unsupported or unreadable image format: {path.name}")
    meta["file"] = str(path)
    meta["filename"] = path.name
    meta["size_kb"] = round(size_bytes / 1024.0, 1)
    return meta


def infer_slot(filename: str) -> str:
    low = filename.lower()
    for slot, hints in SLOT_HINTS.items():
        if any(h in low for h in hints):
            return slot
    return "unclassified"


def audit_image(
    meta: dict[str, Any],
    spec: dict[str, Any],
    *,
    is_hero: bool = False,
    mode: str = "listing",
) -> dict[str, Any]:
    fails: list[dict[str, str]] = []
    warns: list[dict[str, str]] = []
    passes: list[str] = []

    w, h = meta["width"], meta["height"]
    short_edge = min(w, h)
    long_edge = max(w, h)
    ratio = round(long_edge / max(1, short_edge), 2)
    size_kb = meta["size_kb"]
    fmt = meta["format"]

    if fmt not in spec["formats"]:
        fails.append({
            "rule": "format",
            "detail": f"Format '{fmt}' not in allowed formats {spec['formats']}.",
        })
    else:
        passes.append(f"Format '{fmt}' accepted")

    if size_kb > spec["max_file_size_kb"]:
        fails.append({
            "rule": "file_size",
            "detail": f"File size {size_kb} KB exceeds {spec['name']} limit of {spec['max_file_size_kb']} KB.",
        })
    else:
        passes.append(f"File size {size_kb} KB <= {spec['max_file_size_kb']} KB")

    if mode == "detail":
        target_w = spec.get("detail_width_px", 750)
        max_slice = spec.get("detail_max_slice_height_px", 1500)
        if w != target_w and w != spec.get("detail_pc_width_px"):
            warns.append({
                "rule": "detail_width",
                "detail": f"Width is {w}px; {spec['name']} standard detail-page width is {target_w}px"
                + (f" (or {spec['detail_pc_width_px']}px PC)." if spec.get("detail_pc_width_px") else "."),
            })
        else:
            passes.append(f"Detail width {w}px matches {spec['name']} standard")

        if h > max_slice:
            slices = math.ceil(h / max_slice)
            remainder = h - (slices - 1) * max_slice
            tail_ratio = remainder / max_slice
            msg = f"Tall detail image ({h}px > {max_slice}px max slice height). Slice into {slices} panels."
            if tail_ratio < 0.25 and slices >= 2:
                balanced = math.ceil((max_slice + remainder) / 2)
                msg += f" Orphan tail ({remainder}px, {int(tail_ratio*100)}%) detected — rebalance last 2 slices to ~{balanced}px each."
            warns.append({"rule": "detail_slice_height", "detail": msg})
        else:
            passes.append(f"Detail height {h}px within {max_slice}px single-slice limit")
    else:
        if short_edge < spec["min_short_edge_px"]:
            fails.append({
                "rule": "min_resolution",
                "detail": f"Short edge {short_edge}px is below {spec['name']} minimum {spec['min_short_edge_px']}px ({w}x{h}).",
            })
        elif long_edge < spec["min_zoom_px"]:
            warns.append({
                "rule": "zoom_threshold",
                "detail": f"Longest edge {long_edge}px is below zoom threshold {spec['min_zoom_px']}px (recommended {spec['recommended_zoom_px']}px).",
            })
        elif long_edge < spec["recommended_zoom_px"]:
            warns.append({
                "rule": "recommended_resolution",
                "detail": f"Longest edge {long_edge}px meets zoom minimum ({spec['min_zoom_px']}px) but is below recommended {spec['recommended_zoom_px']}px.",
            })
        else:
            passes.append(f"Resolution {w}x{h} meets recommended zoom threshold ({spec['recommended_zoom_px']}px)")

        if long_edge > spec["max_long_edge_px"]:
            fails.append({
                "rule": "max_resolution",
                "detail": f"Longest edge {long_edge}px exceeds {spec['name']} max {spec['max_long_edge_px']}px.",
            })

        if ratio > spec["max_aspect_ratio"]:
            fails.append({
                "rule": "aspect_ratio",
                "detail": f"Aspect ratio {ratio}:1 exceeds {spec['name']} max {spec['max_aspect_ratio']}:1.",
            })
        else:
            passes.append(f"Aspect ratio {ratio}:1 <= {spec['max_aspect_ratio']}:1")

        if is_hero:
            pm = meta.get("pixel_metrics")
            if pm:
                if spec["hero_forbids_alpha"] and pm["border_transparent_pct"] > 1.0:
                    fails.append({
                        "rule": "hero_transparent_background",
                        "detail": f"Hero border has {pm['border_transparent_pct']}% transparent pixels. Export opaque #FFFFFF instead of transparent PNG.",
                    })
                if spec["hero_requires_pure_white"]:
                    if pm["border_pure_white_pct"] >= 95.0:
                        passes.append(f"Hero border pure white #FFFFFF ({pm['border_pure_white_pct']}%)")
                    elif pm["border_pure_white_pct"] + pm["border_near_white_pct"] >= 90.0:
                        warns.append({
                            "rule": "hero_off_white",
                            "detail": f"Hero border is off-white/light gray (only {pm['border_pure_white_pct']}% exact #FFFFFF, {pm['border_near_white_pct']}% near-white). Normalize background to RGB(255,255,255).",
                        })
                    else:
                        fails.append({
                            "rule": "hero_not_white",
                            "detail": f"Hero border fails pure-white check ({pm['border_pure_white_pct']}% #FFFFFF, {pm['border_transparent_pct']}% transparent).",
                        })

                fill = pm["subject_longest_edge_fill"]
                if fill > 0:
                    if fill < spec["hero_min_fill_ratio"]:
                        warns.append({
                            "rule": "hero_subject_fill",
                            "detail": f"Product occupies ~{int(fill*100)}% of frame longest edge (target ~{int(spec['hero_target_fill_ratio']*100)}%). Crop tighter and re-center.",
                        })
                    else:
                        passes.append(f"Product subject fill ~{int(fill*100)}% meets target")
            elif spec["hero_requires_pure_white"]:
                warns.append({
                    "rule": "pixel_check_skipped",
                    "detail": "Pure-white pixel check requires PNG or installed Pillow for JPEG/WebP.",
                })

    status = "FAIL" if fails else ("WARN" if warns else "PASS")
    return {
        "file": meta["filename"],
        "path": meta["file"],
        "role": "hero" if is_hero else ("detail" if mode == "detail" else infer_slot(meta["filename"])),
        "dimensions": f"{w}x{h}",
        "size_kb": size_kb,
        "format": fmt,
        "pixel_metrics": meta.get("pixel_metrics"),
        "status": status,
        "fails": fails,
        "warns": warns,
        "passes": passes,
    }


def collect_images(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    return sorted(
        p for p in target.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def build_report(
    target: Path,
    platform_key: str,
    *,
    force_hero: bool = False,
    mode: str = "listing",
) -> dict[str, Any]:
    specs = load_specs()
    if platform_key not in specs:
        raise ValueError(f"Unknown platform '{platform_key}'. Use --list-platforms to see all 26.")
    spec = specs[platform_key]
    files = collect_images(target)
    if not files:
        raise ValueError(f"No supported image files found in {target}")

    results = []
    for idx, fpath in enumerate(files):
        meta = inspect_image(fpath)
        is_hero = force_hero or (mode == "listing" and (idx == 0 or infer_slot(fpath.name) == "hero"))
        results.append(audit_image(meta, spec, is_hero=is_hero, mode=mode))

    slot_audit = None
    if mode == "listing" and target.is_dir():
        found_slots = {r["role"] for r in results}
        recommended = ["hero", "lifestyle", "infographic", "dimensions", "detail", "comparison", "packaging"]
        missing = [s for s in recommended if s not in found_slots]
        slot_audit = {
            "total_images": len(results),
            "recommended_min_slots": spec["recommended_slots"],
            "detected_slots": sorted(found_slots),
            "missing_recommended_slots": missing,
        }

    fail_count = sum(1 for r in results if r["status"] == "FAIL")
    warn_count = sum(1 for r in results if r["status"] == "WARN")
    pass_count = sum(1 for r in results if r["status"] == "PASS")

    return {
        "platform": platform_key,
        "platform_name": spec["name"],
        "mode": mode,
        "summary": {
            "total": len(results),
            "pass": pass_count,
            "warn": warn_count,
            "fail": fail_count,
        },
        "slot_audit": slot_audit,
        "images": results,
    }


def render_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        f"# Ecommerce Listing QA Report — {report['platform_name']}",
        "",
        f"- **Mode**: `{report['mode']}` | **Total**: {s['total']} | **PASS**: {s['pass']} | **WARN**: {s['warn']} | **FAIL**: {s['fail']}",
        "",
        "## Per-Image Audit",
        "",
        "| File | Role | Dimensions | Size | Status | Top Issue |",
        "| --- | --- | --- | ---: | --- | --- |",
    ]
    for r in report["images"]:
        top = r["fails"][0]["detail"] if r["fails"] else (r["warns"][0]["detail"] if r["warns"] else "All checks passed")
        lines.append(
            f"| `{r['file']}` | `{r['role']}` | {r['dimensions']} | {r['size_kb']} KB | **{r['status']}** | {top} |"
        )
    if report.get("slot_audit"):
        sa = report["slot_audit"]
        lines += [
            "",
            "## Listing Slot Coverage",
            "",
            f"- Images provided: **{sa['total_images']}** (recommended: **{sa['recommended_min_slots']}+**)",
            f"- Detected slots by filename: {', '.join(f'`{x}`' for x in sa['detected_slots'])}",
            f"- Missing high-conversion slots: {', '.join(f'`{x}`' for x in sa['missing_recommended_slots']) or 'None'}",
        ]
    lines += [
        "",
        "---",
        "*Audited locally with [ecom-listing-qa](https://github.com/oscar-47/ecom-listing-qa) (MIT). Need browser-based white-background fixing, detail-page slicing, or AI product visual generation? Free no-login tools & MCP server maintained by [Shopix AI](https://shopix-ai.company/en/tools) (CN: [shopixai.cn/zh/tools](https://shopixai.cn/zh/tools)).*",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Offline ecommerce product image & listing QA auditor (26 platforms).")
    ap.add_argument("target", nargs="?", help="Image file or folder of listing images")
    ap.add_argument("--platform", default="amazon", help="Target marketplace key (default: amazon)")
    ap.add_argument("--mode", choices=("listing", "detail"), default="listing", help="Audit mode: listing or detail")
    ap.add_argument("--hero", action="store_true", help="Treat every input image as a primary hero image")
    ap.add_argument("--list-platforms", action="store_true", help="List all 26 supported marketplaces and exit")
    ap.add_argument("--json", dest="json_out", help="Write full JSON report to path")
    ap.add_argument("--md", dest="md_out", help="Write Markdown report to path")
    args = ap.parse_args(argv)

    if args.list_platforms:
        specs = load_specs()
        for k, v in specs.items():
            print(f"{k:18s} | {v['region']:6s} | {v['name']} (min {v['min_short_edge_px']}px, <= {v['max_file_size_kb']}KB)")
        return 0

    if not args.target:
        ap.error("Provide an image file or directory path, or --list-platforms")

    report = build_report(Path(args.target), args.platform, force_hero=args.hero, mode=args.mode)
    md = render_markdown(report)
    print(md)

    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md_out).write_text(md, encoding="utf-8")

    return 1 if report["summary"]["fail"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
