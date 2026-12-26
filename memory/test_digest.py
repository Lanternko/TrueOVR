"""Regression checks for task routing. Run python -m unittest memory.test_digest."""
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from memory import build_digest as digest

ROOT = Path(__file__).resolve().parents[1]


class DigestTests(unittest.TestCase):
    def test_real_headings_accounted_for(self):
        active = digest.build(digest.TOPICS)
        full = digest.build()
        for src in digest.SOURCES:
            data = (ROOT / "memory" / src["file"]).read_text("utf8")
            ids = re.findall(r"^#+\s*([LR]-\d+)", data, re.M)
            ids = [i for i in ids if i != src["prefix"] + "-999"]
            entries = digest.parse_entries(data, src["prefix"])
            self.assertEqual(ids, [i for i, _ in entries])
            for i, fields in entries:
                self.assertIn(i, full)
                enabled = digest.short_status(fields["狀態"]) == "有效"
                self.assertEqual(active.count("- " + i + " "), int(enabled), i)

    def test_recent_rulings(self):
        entries = digest.parse_entries(digest.read(ROOT / "memory/rulings.md"), "R")
        self.assertTrue({f"R-{n}" for n in range(199, 207)} <= dict(entries).keys())
        self.assertIn("R-199", digest.build(["research"]))
        if "R-207" in dict(entries):
            self.assertIn("R-207", digest.build(["team"]))
        example = "### R-207 賽程預測\n- 領域：team\n- 狀態：有效"
        with patch.object(digest, "read", return_value=example):
            self.assertIn("R-207 賽程預測", digest.build(["team"]))
        self.assertNotIn("R-205", digest.build(digest.TOPICS))
        self.assertNotIn("L-157", digest.build(digest.TOPICS))

    def test_parse_variants(self):
        data = "### R-999\n### R-001\n- 裁決：\n  - 第二行\n### R-002 標題\n"
        rows = dict(digest.parse_entries(data, "R"))
        self.assertEqual(set(rows), {"R-001", "R-002"})
        self.assertIn("第二行", rows["R-001"]["裁決"])
        self.assertEqual(rows["R-002"]["標題"], "標題")
        with self.assertRaises(ValueError):
            digest.parse_entries(data + data, "R")

    def test_partial_and_complete_replacement(self):
        self.assertEqual(digest.short_status("有效（已被 R-206 升級取代）"), "被取代")
        self.assertEqual(digest.short_status("有效，部分由 R-095 取代"), "有效")

    def test_invalid_metadata(self):
        for field in ["", "- 領域：typo", "- 領域：team\n- 摘要：" + "長" * 91]:
            with patch.object(digest, "read", return_value="### L-001 標題\n- 狀態：有效\n" + field):
                with self.assertRaises(ValueError):
                    digest.build()

    def test_routes(self):
        self.assertNotIn("L-156", digest.build(["ui"]))
        self.assertIn("至少 5 分", digest.build(["trade"]))
        if "### L-156" in digest.read(ROOT / "memory/lessons.md"):
            self.assertIn("真實賽前紀錄", digest.build(["team"]))
        self.assertEqual(digest.build(["team", "research"]).count("L-134"), 1)
        for topic in digest.TOPICS:
            self.assertRegex(digest.build([topic]), r"- [LR]-\d+")
        for f in (ROOT / ".claude/skills").glob("role-*/SKILL.md"):
            self.assertNotIn("digest.md", f.read_text("utf8"))
        self.assertIn("docs/DESIGN.md", (ROOT / "CLAUDE.md").read_text("utf8"))

    def test_research_tracks(self):
        for track, number in digest.TRACKS.items():
            output = digest.research_context(track)
            self.assertEqual(output.count("### 軌道"), 1)
            self.assertIn("### 軌道" + number, output)
            for term in ("強制換軸", "Human-Only Gate", "E-349", "E-355"):
                self.assertIn(term, output)

    def test_closed_directions(self):
        closed = (ROOT / "memory/closed_directions.md").read_text("utf8")
        self.assertLessEqual(len(closed.encode()), 6144)
        for i in ["E-346", "E-349", "E-355"]:
            self.assertIn(i, closed)
