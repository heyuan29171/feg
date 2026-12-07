#!/usr/bin/env python3
"""扫描文稿里的中文 AI 八股。零依赖；docx 需要可选安装 python-docx。

用法：
    python tools/scan.py 文稿.md
    python tools/scan.py 目录/ --min-severity high
    python tools/scan.py 文稿.docx --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import LexiconError, load_categories, validate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}
TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".rst", ""}
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}
IGNORE_MARKER = "feg:ignore"


def load_rules() -> list[dict]:
    rules = []
    for cat in load_categories():
        for item in cat["items"]:
            pattern = re.compile(item["pattern"] if item["type"] == "regex" else re.escape(item["pattern"]))
            rules.append({
                "id": item["id"],
                "category": cat["name"],
                "severity": item["severity"],
                "regex": pattern,
                "display": item.get("label") or item["pattern"],
                "why": item["why"],
            })
    return rules


def iter_files(targets: list[str], allow_docx: bool):
    for target in targets:
        path = Path(target)
        if path.is_dir():
            for child in sorted(path.rglob("*")):
                if not child.is_file() or any(part in SKIP_DIRS for part in child.parts):
                    continue
                if child.suffix.lower() == ".docx":
                    if allow_docx:
                        yield child
                elif child.suffix.lower() in TEXT_SUFFIXES:
                    yield child
        elif path.is_file():
            yield path
        else:
            print(f"跳过不存在的路径：{target}", file=sys.stderr)


def iter_units(path: Path, allow_docx: bool):
    """产出 (行号, 文本)。md 跳过 fenced code block。"""
    if path.suffix.lower() == ".docx":
        if not allow_docx:
            return
        try:
            from docx import Document  # type: ignore
        except ImportError:
            print(f"{path}: 未安装 python-docx，跳过", file=sys.stderr)
            return
        for idx, para in enumerate(Document(str(path)).paragraphs, start=1):
            text = para.text.strip()
            if text and IGNORE_MARKER not in text:
                yield idx, text
        return

    in_fence = False
    for lineno, raw in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
        stripped = raw.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped or IGNORE_MARKER in raw:
            continue
        yield lineno, raw


def scan_file(path: Path, rules: list[dict], allow_docx: bool) -> list[dict]:
    hits = []
    for lineno, text in iter_units(path, allow_docx):
        for rule in rules:
            for match in rule["regex"].finditer(text):
                hits.append({
                    "file": str(path),
                    "line": lineno,
                    "column": match.start() + 1,
                    "id": rule["id"],
                    "category": rule["category"],
                    "severity": rule["severity"],
                    "match": match.group(0),
                    "display": rule["display"],
                    "why": rule["why"],
                })
    return hits


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="扫描中文 AI 八股")
    parser.add_argument("targets", nargs="+", help="文件或目录")
    parser.add_argument("--min-severity", choices=list(SEVERITY_RANK), default="low",
                        help="只报告该级别及以上，默认 low")
    parser.add_argument("--category", action="append", help="只扫描指定分类 id，可重复")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--no-docx", action="store_true", help="不扫描 .docx")
    parser.add_argument("--fail-on", choices=["high", "medium", "low", "none"], default="high",
                        help="命中到该级别时返回退出码 1，默认 high")
    args = parser.parse_args(argv)

    try:
        categories = load_categories()
        validate(categories)
    except LexiconError as exc:
        print(exc, file=sys.stderr)
        return 1

    rules = load_rules()
    threshold = SEVERITY_RANK[args.min_severity]
    if args.category:
        wanted = set(args.category)
        known = {c["id"] for c in categories}
        unknown = wanted - known
        if unknown:
            print(f"未知分类 id：{', '.join(sorted(unknown))}", file=sys.stderr)
            return 1
        rule_cat = {c["name"]: c["id"] for c in categories}
        rules = [r for r in rules if rule_cat[r["category"]] in wanted]

    all_hits = []
    for path in iter_files(args.targets, allow_docx=not args.no_docx):
        for hit in scan_file(path, rules, allow_docx=not args.no_docx):
            if SEVERITY_RANK[hit["severity"]] <= threshold:
                all_hits.append(hit)

    all_hits.sort(key=lambda h: (h["file"], h["line"], h["column"]))

    if args.json:
        print(json.dumps(all_hits, ensure_ascii=False, indent=2))
    else:
        for hit in all_hits:
            print(f"{hit['file']}:{hit['line']}:{hit['column']} "
                  f"[{hit['severity']}] {hit['category']} · {hit['display']}")
            print(f"    {hit['match']} ← {hit['why']}")
        if all_hits:
            by_sev = {s: sum(1 for h in all_hits if h["severity"] == s) for s in SEVERITY_RANK}
            print(f"\n共 {len(all_hits)} 处：高 {by_sev['high']} · 中 {by_sev['medium']} · 低 {by_sev['low']}")
        else:
            print("没有命中。")

    if args.fail_on != "none":
        barrier = SEVERITY_RANK[args.fail_on]
        if any(SEVERITY_RANK[h["severity"]] <= barrier for h in all_hits):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
