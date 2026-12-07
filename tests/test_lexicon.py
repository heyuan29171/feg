# -*- coding: utf-8 -*-
"""词表与派生文件的自检。运行：python -m unittest discover -s tests"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import scan  # noqa: E402


class LexiconTest(unittest.TestCase):
    def setUp(self):
        self.categories = build.load_categories()

    def test_lexicon_valid(self):
        build.validate(self.categories)

    def test_literal_patterns_are_plain_text(self):
        offenders = []
        for cat in self.categories:
            for item in cat["items"]:
                if item["type"] != "literal":
                    continue
                if any(ch in item["pattern"] for ch in "[]()|*?+\\^$"):
                    offenders.append(f"{cat['id']}:{item['id']}")
        self.assertEqual(offenders, [], f"literal 条目里不应出现正则符号：{offenders}")

    def test_dist_is_up_to_date(self):
        outputs = build.render(self.categories)
        for name, content in outputs.items():
            path = ROOT / "dist" / name
            self.assertTrue(path.is_file(), f"缺少 dist/{name}，先运行 python tools/build.py")
            self.assertEqual(path.read_text(encoding="utf-8"), content,
                             f"dist/{name} 已过期，运行 python tools/build.py")


class ScanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = scan.load_rules()

    def hits(self, name):
        path = ROOT / "tests" / "fixtures" / name
        return scan.scan_file(path, self.rules, allow_docx=False)

    def test_bad_sample_hits_expected(self):
        found = {h["id"] for h in self.hits("bad-sample.md")}
        expected = {
            "conn-notably",
            "conn-with-development",
            "contr-not-x-but-y",
            "pseudo-plainly",
            "boss-steady",
            "hollow-essentially",
            "neg-no-nor",
            "uns-research",
            "eng-bottom",
            "coun-catch-abstract",
            "trans-through-to",
        }
        self.assertEqual(expected - found, set(), f"漏检：{sorted(expected - found)}")

    def test_good_sample_is_clean(self):
        hits = self.hits("good-sample.md")
        self.assertEqual(hits, [], "干净样本被误报：" + str([(h["id"], h["match"]) for h in hits]))

    def test_fenced_code_block_is_skipped(self):
        hits = self.hits("fenced-sample.md")
        self.assertEqual(hits, [], "代码块内的内容不应被扫描")

    def test_negation_clause_rule(self):
        hits = self.hits("negation-sample.md")
        ids = {h["id"] for h in hits}
        self.assertIn("neg-clause-after-main", ids, "主句 + 否定分句必须命中")
        self.assertIn("neg-synonym-family", ids, "同义替换（不用/不需要）必须命中")
        lines = {h["line"] for h in hits}
        self.assertNotIn(15, lines, "带 feg:ignore 的行应跳过")
        self.assertNotIn(17, lines, "带 feg:ignore 的行应跳过")


if __name__ == "__main__":
    unittest.main()
