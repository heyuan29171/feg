# -*- coding: utf-8 -*-
"""Positive and negative editorial cases, including the CLI used by writers."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import scan  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
CHAIN = "context-empty-promise-chain"
MIRROR = "context-mirrored-conclusion"
ALL = {"zh-hollow", "zh-contrast"}


class EditorialTest(unittest.TestCase):
    def review(self, name, categories=ALL):
        return scan.review_file(FIXTURES / name, categories, allow_docx=False)

    def review_text(self, text, categories=ALL):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.md"
            path.write_text(text, encoding="utf-8")
            return scan.review_file(path, categories, allow_docx=False)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(ROOT / "tools" / "scan.py"), *map(str, args)],
            cwd=ROOT, text=True, encoding="utf-8", capture_output=True, check=False,
        )

    def test_chains_have_stable_original_coordinates(self):
        hits = self.review("editorial-positive.md")
        self.assertEqual([(h["id"], h["line"], h["column"]) for h in hits],
                         [(CHAIN, 3, 1), (MIRROR, 6, 1), (CHAIN, 9, 3)])
        self.assertTrue(all(h["severity"] == "high" for h in hits))
        self.assertIn("\n打造", hits[0]["match"])

    def test_technical_terms_comparisons_and_anchored_detail_are_not_hits(self):
        self.assertEqual(self.review("editorial-negative.md"), [])

    def test_subject_before_role_does_not_hide_chain(self):
        hits = self.review_text("平台以精细化运营为抓手，通过统一接口打通协同体系，最终打造智能服务生态。\n")
        self.assertEqual([(h["id"], h["line"], h["column"]) for h in hits], [(CHAIN, 1, 3)])

    def test_quoted_examples_are_not_treated_as_details(self):
        for example in ("示例写着“响应 50 毫秒”。", "示例写着 `响应 50 毫秒`。"):
            with self.subTest(example=example):
                hits = self.review_text(
                    example + "\n"
                    "以精细化运营为抓手，打通全链路协同体系，打造智能服务生态。\n"
                )
                self.assertEqual([h["id"] for h in hits], [CHAIN])

    def test_real_units_and_citations_are_details(self):
        for detail in ("实测响应 50ms响应。", "《节水规程》第 5 条要求按此执行。"):
            with self.subTest(detail=detail):
                hits = self.review_text(
                    detail + "\n"
                    "以精细化运营为抓手，打通全链路协同体系，打造智能服务生态。\n"
                )
                self.assertEqual(hits, [])

    def test_filter_categories(self):
        self.assertEqual([h["id"] for h in self.review("editorial-positive.md", {"zh-contrast"})], [MIRROR])
        self.assertEqual(self.review("editorial-positive.md", {"zh-purpose"}), [])

    def test_cli_default_reports_and_gates_on_real_context(self):
        r = self.cli(FIXTURES / "editorial-positive.md", "--json")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual([h["id"] for h in json.loads(r.stdout)], [CHAIN, MIRROR, CHAIN])
        r = self.cli(FIXTURES / "editorial-positive.md", "--json", "--fail-on", "none",
                     "--category", "zh-contrast")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([h["id"] for h in json.loads(r.stdout)], [MIRROR])
        r = self.cli(FIXTURES / "editorial-negative.md", "--json")
        self.assertEqual((r.returncode, json.loads(r.stdout)), (0, []))

    def test_lexicon_profile_keeps_prior_phrase_checks(self):
        r = self.cli(FIXTURES / "bad-sample.md", "--json", "--profile", "lexicon",
                     "--category", "zh-hollow")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("hollow-essentially", {h["id"] for h in json.loads(r.stdout)})

    def test_exported_prompts_preserve_technical_terms_and_forbid_fabricated_digits(self):
        outputs = build.render(build.load_categories())
        for name in ("negative-prompt.zh.md", "negative-prompt.zh.txt"):
            with self.subTest(name=name):
                self.assertIn("不是禁词", outputs[name])
                self.assertIn("不能判断作者身份", outputs[name])
                self.assertIn("不补造数字", outputs[name])
                self.assertIn("专业术语", outputs[name])
