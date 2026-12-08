#!/usr/bin/env python3
"""Unit tests for audit_listing.py using zero external dependencies."""
from __future__ import annotations

import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import audit_listing as al  # noqa: E402


def make_png(path: Path, width: int, height: int, bg_rgba: tuple[int, int, int, int], box_ratio: float = 0.85, fg_rgba=(40, 60, 90, 255)) -> None:
    """Create a valid RGBA PNG using only stdlib zlib + struct."""
    bx0 = int(width * (1 - box_ratio) / 2)
    bx1 = width - bx0
    by0 = int(height * (1 - box_ratio) / 2)
    by1 = height - by0
    bg_px = bytes(bg_rgba)
    fg_px = bytes(fg_rgba)

    rows = []
    bg_row = b"\x00" + bg_px * width
    mid_row = b"\x00" + bg_px * bx0 + fg_px * max(0, bx1 - bx0) + bg_px * (width - bx1)
    for y in range(height):
        rows.append(mid_row if by0 <= y < by1 else bg_row)
    raw = b"".join(rows)

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def make_minimal_jpeg(path: Path, width: int, height: int, pad_bytes: int = 0) -> None:
    """Create a minimal valid JPEG header with SOF0 dimensions."""
    sof0 = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    data = b"\xff\xd8" + app0 + sof0 + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + (b"\x00" * pad_bytes) + b"\xff\xd9"
    path.write_bytes(data)


class TestAuditListing(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_26_platforms_loaded(self) -> None:
        specs = al.load_specs()
        self.assertEqual(len(specs), 26)
        for key in ("amazon", "shopify", "tiktok_shop", "taobao", "jd", "pinduoduo", "coupang", "gmarket", "rakuten"):
            self.assertIn(key, specs)

    def test_amazon_hero_pass(self) -> None:
        p = self.dir / "01_hero.png"
        make_png(p, 1600, 1600, (255, 255, 255, 255), box_ratio=0.86)
        report = al.build_report(p, "amazon", force_hero=True)
        self.assertEqual(report["summary"]["fail"], 0)
        self.assertEqual(report["summary"]["warn"], 0)
        self.assertEqual(report["images"][0]["status"], "PASS")

    def test_amazon_hero_off_white_warns(self) -> None:
        p = self.dir / "01_hero_gray.png"
        make_png(p, 1600, 1600, (248, 248, 248, 255), box_ratio=0.86)
        report = al.build_report(p, "amazon", force_hero=True)
        self.assertEqual(report["images"][0]["status"], "WARN")
        rules = [w["rule"] for w in report["images"][0]["warns"]]
        self.assertIn("hero_off_white", rules)

    def test_amazon_hero_transparent_fails(self) -> None:
        p = self.dir / "01_hero_alpha.png"
        make_png(p, 1600, 1600, (255, 255, 255, 0), box_ratio=0.86)
        report = al.build_report(p, "amazon", force_hero=True)
        self.assertEqual(report["images"][0]["status"], "FAIL")
        rules = [f["rule"] for f in report["images"][0]["fails"]]
        self.assertIn("hero_transparent_background", rules)

    def test_low_res_fails(self) -> None:
        p = self.dir / "small.png"
        make_png(p, 400, 400, (255, 255, 255, 255), box_ratio=0.85)
        report = al.build_report(p, "amazon", force_hero=True)
        self.assertEqual(report["images"][0]["status"], "FAIL")
        rules = [f["rule"] for f in report["images"][0]["fails"]]
        self.assertIn("min_resolution", rules)

    def test_jd_500kb_limit_fails(self) -> None:
        p = self.dir / "jd_heavy.jpg"
        make_minimal_jpeg(p, 1000, 1000, pad_bytes=560 * 1024)
        report = al.build_report(p, "jd", force_hero=False)
        rules = [f["rule"] for f in report["images"][0]["fails"]]
        self.assertIn("file_size", rules)

    def test_taobao_detail_orphan_tail_warns(self) -> None:
        p = self.dir / "detail_long.png"
        make_png(p, 750, 3200, (255, 255, 255, 255), box_ratio=0.9)
        report = al.build_report(p, "taobao", mode="detail")
        rules = [w["rule"] for w in report["images"][0]["warns"]]
        self.assertIn("detail_slice_height", rules)
        self.assertIn("Orphan tail", report["images"][0]["warns"][0]["detail"])

    def test_directory_slot_coverage(self) -> None:
        make_png(self.dir / "01_hero.png", 1600, 1600, (255, 255, 255, 255), box_ratio=0.86)
        make_png(self.dir / "02_lifestyle.png", 1600, 1600, (220, 210, 200, 255), box_ratio=0.8)
        report = al.build_report(self.dir, "amazon", mode="listing")
        self.assertIsNotNone(report["slot_audit"])
        self.assertIn("infographic", report["slot_audit"]["missing_recommended_slots"])
        md = al.render_markdown(report)
        self.assertIn("Listing Slot Coverage", md)


if __name__ == "__main__":
    unittest.main()
