#!/usr/bin/env python3
"""从 lexicon/ 生成 dist/ 下的派生文件。零依赖，只用标准库。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEXICON_DIR = ROOT / "lexicon"
DIST_DIR = ROOT / "dist"
VERSION_FILE = ROOT / "VERSION"

CATEGORY_ORDER = [
    "zh-connective",
    "zh-structure",
    "zh-heading",
    "zh-contrast",
    "zh-purpose",
    "zh-pseudo-human",
    "zh-hollow",
    "zh-negation",
    "zh-meta",
    "zh-unsourced",
    "zh-engineer",
    "zh-redundant",
    "zh-counselor",
    "zh-translation",
    "zh-roleplay-boss",
    "zh-closing",
    "zh-punct",
]

SEVERITIES = ("high", "medium", "low")
SEVERITY_LABEL = {"high": "高", "medium": "中", "low": "低"}
TYPES = ("literal", "regex")


class LexiconError(Exception):
    pass


def load_categories() -> list[dict]:
    if not LEXICON_DIR.is_dir():
        raise LexiconError(f"找不到词表目录：{LEXICON_DIR}")

    categories = []
    for path in sorted(LEXICON_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise LexiconError(f"{path.name}: JSON 解析失败 - {exc}") from exc
        data["_file"] = path.name
        categories.append(data)

    if not categories:
        raise LexiconError("lexicon/ 里没有词表文件")

    rank = {cid: i for i, cid in enumerate(CATEGORY_ORDER)}
    categories.sort(key=lambda c: (rank.get(c.get("id", ""), len(rank)), c.get("id", "")))
    return categories


def validate(categories: list[dict]) -> None:
    errors: list[str] = []
    seen_ids: dict[str, str] = {}
    seen_cat_ids: set[str] = set()

    for cat in categories:
        cid = cat.get("id", "")
        fname = cat.get("_file", "?")
        for field in ("id", "name", "summary"):
            if not cat.get(field):
                errors.append(f"{fname}: 缺少顶层字段 {field}")
        if cid in seen_cat_ids:
            errors.append(f"{fname}: 分类 id 重复：{cid}")
        seen_cat_ids.add(cid)

        items = cat.get("items")
        if not isinstance(items, list) or not items:
            errors.append(f"{fname}: items 必须是非空数组")
            continue

        for idx, item in enumerate(items):
            where = f"{fname}[{idx}]"
            iid = item.get("id", "")
            if not iid:
                errors.append(f"{where}: 缺少 id")
                continue
            where = f"{fname}:{iid}"
            if iid in seen_ids:
                errors.append(f"{where}: 条目 id 与 {seen_ids[iid]} 重复")
            seen_ids[iid] = fname

            etype = item.get("type")
            if etype not in TYPES:
                errors.append(f"{where}: type 必须是 {TYPES}，实际 {etype!r}")

            pattern = item.get("pattern", "")
            if not pattern:
                errors.append(f"{where}: 缺少 pattern")
            elif etype == "regex":
                try:
                    re.compile(pattern)
                except re.error as exc:
                    errors.append(f"{where}: 正则无法编译 - {exc}")
                if not item.get("label"):
                    errors.append(f"{where}: regex 类型必须提供 label（人类可读写法）")

            if item.get("severity") not in SEVERITIES:
                errors.append(f"{where}: severity 必须是 {SEVERITIES}")
            for field in ("why", "fix"):
                if not item.get(field):
                    errors.append(f"{where}: 缺少 {field}")

    if errors:
        raise LexiconError("词表校验失败：\n  - " + "\n  - ".join(errors))


def read_version() -> str:
    if VERSION_FILE.is_file():
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    return "0.0.0"


def entry_label(item: dict) -> str:
    if item["type"] == "regex":
        return f"【{item['label']}】"
    return item["pattern"]


def sort_items(items: list[dict]) -> list[dict]:
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    return sorted(items, key=lambda i: rank[i["severity"]])


def build_lexicon_json(categories: list[dict], version: str) -> str:
    payload = {
        "name": "feg",
        "version": version,
        "description": "中文文稿风格复核词表：提供候选表达和扫描线索，不判断作者身份。",
        "license": "MIT",
        "homepage": "https://github.com/heyuan29171/feg",
        "categories": [
            {
                "id": cat["id"],
                "name": cat["name"],
                "summary": cat["summary"],
                "items": sort_items(cat["items"]),
            }
            for cat in categories
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


PROMPT_GUIDANCE = (
    "按全文语境复核，下面列的是线索，不是禁词，也不能判断作者身份。",
    "重点检查连着几个抽象承诺、反复用同一句式抬高结论、改写后信息量没有增加的段落。",
    "能具体写，就写做了什么、影响谁、依据是什么；没有证据就收窄结论或说明待核实，不补造数字。",
    "专业术语、有实际区别的对照、必要的条件和限制应保留。不要只换同义词。",
)


def build_negative_prompt_md(categories: list[dict], version: str) -> str:
    total = sum(len(c["items"]) for c in categories)
    lines = [
        "# 中文 AI 八股负面提示词",
        "",
        f"> feg v{version} · {len(categories)} 类 · {total} 条。由 `lexicon/` 生成，不要手改。",
        "> 标【】的是句式模板；字面提示也要放回原文判断。",
        *(f"> {line}" for line in PROMPT_GUIDANCE),
        "",
    ]
    for cat in categories:
        lines.append(f"## {cat['name']}")
        lines.append("")
        lines.append(cat["summary"])
        lines.append("")
        lines.append("、".join(entry_label(i) for i in sort_items(cat["items"])))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_negative_prompt_txt(categories: list[dict]) -> str:
    out = [*PROMPT_GUIDANCE, ""]
    for cat in categories:
        out.append(cat["name"] + "：" + "、".join(entry_label(i) for i in sort_items(cat["items"])))
    return "\n".join(out) + "\n"


def build_catalog_md(categories: list[dict], version: str) -> str:
    total = sum(len(c["items"]) for c in categories)
    lines = [
        "# feg 词条目录",
        "",
        f"> feg v{version} · {len(categories)} 类 · {total} 条。由 `lexicon/` 生成，不要手改。",
        "",
    ]
    for cat in categories:
        lines.append(f"## {cat['name']}（{cat['id']}）")
        lines.append("")
        lines.append(cat["summary"])
        lines.append("")
        lines.append("| 级别 | 表达 | 为什么 | 怎么改 |")
        lines.append("|---|---|---|---|")
        for item in sort_items(cat["items"]):
            expr = entry_label(item).replace("|", "\\|")
            why = item["why"].replace("|", "\\|")
            fix = item["fix"].replace("|", "\\|")
            lines.append(f"| {SEVERITY_LABEL[item['severity']]} | {expr} | {why} | {fix} |")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render(categories: list[dict]) -> dict[str, str]:
    version = read_version()
    return {
        "lexicon.json": build_lexicon_json(categories, version),
        "offline.html": (ROOT / "tools" / "offline.template.html").read_text(encoding="utf-8").replace(
            "__FEG_DATA__", build_lexicon_json(categories, version).replace("<", "\\u003c")
        ),
        "negative-prompt.zh.md": build_negative_prompt_md(categories, version),
        "negative-prompt.zh.txt": build_negative_prompt_txt(categories),
        "catalog.md": build_catalog_md(categories, version),
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="生成 dist/ 派生文件")
    parser.add_argument("--check", action="store_true", help="只检查 dist/ 是否最新，不写文件")
    parser.add_argument("--quiet", action="store_true", help="不打印统计")
    args = parser.parse_args(argv)

    try:
        categories = load_categories()
        validate(categories)
    except LexiconError as exc:
        print(exc, file=sys.stderr)
        return 1

    outputs = render(categories)
    stale = []

    if args.check:
        for name, content in outputs.items():
            path = DIST_DIR / name
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(name)
        if stale:
            print("dist/ 已过期，请运行 python tools/build.py：" + ", ".join(stale), file=sys.stderr)
            return 1
    else:
        DIST_DIR.mkdir(parents=True, exist_ok=True)
        for name, content in outputs.items():
            (DIST_DIR / name).write_bytes(content.encode("utf-8"))

    if not args.quiet:
        total = sum(len(c["items"]) for c in categories)
        high = sum(1 for c in categories for i in c["items"] if i["severity"] == "high")
        status = "最新" if args.check and not stale else ("已过期" if stale else "已生成")
        print(f"feg v{read_version()} · {len(categories)} 类 · {total} 条 · 高 {high} 条 · dist/ {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
