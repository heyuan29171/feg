#!/usr/bin/env python3
"""扫描中文文稿中的模板化表达。零依赖；docx 需要可选安装 python-docx。

用法：
    python tools/scan.py 文稿.md
    python tools/scan.py 目录/ --min-severity high
    python tools/scan.py 文稿.docx --json
    python tools/scan.py 文稿.md --profile lexicon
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
                relative_parts = child.relative_to(path).parts
                if not child.is_file() or any(part.casefold() in SKIP_DIRS for part in relative_parts):
                    continue
                if child.suffix.lower() == ".docx":
                    if allow_docx:
                        yield child
                elif child.suffix.lower() in TEXT_SUFFIXES:
                    yield child
        elif path.is_file():
            suffix = path.suffix.lower()
            if suffix == ".docx":
                if allow_docx:
                    yield path
            elif suffix in TEXT_SUFFIXES:
                yield path
            else:
                print(f"跳过不支持的文件类型：{target}", file=sys.stderr)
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

    fence = None
    for lineno, raw in enumerate(path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), start=1):
        stripped = raw.strip()
        marker = re.match(r"^(`{3,}|~{3,})(.*)$", stripped)
        if fence is not None:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                fence = None
            continue
        if marker:
            fence = (marker[1][0], len(marker[1]))
            continue
        if not stripped or IGNORE_MARKER in raw:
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


# These are clause roles, not a stop-word list. A lone term never fires a finding.
# A clause may start with a subject or adverb before the role, so do not anchor to start.
CLAUSE_ROLES = (
    re.compile(r"(?:以[^，,。；;]{2,18}为(?:抓手|着力点|牵引|支撑)|"
               r"围绕[^，,。；;]{2,18}(?:目标|需求|痛点)|(?:多维(?:度)?|全方位)发力)"),
    re.compile(r"(?:(?:赋能|助力|深化)[^，,。；;]{2,18}|"
               r"(?:打通|夯实|强化|完善)[^，,。；;]{1,14}(?:链路|底座|机制|体系|协同))"),
    re.compile(r"(?:(?:打造|构建|形成)[^，,。；;]{0,14}(?:生态|闭环|新格局|新范式)|"
               r"(?:推动|实现)[^，,。；;]{0,14}(?:高质量发展|提质增效|价值跃迁|全面升级))"),
)
MIRROR = re.compile(
    r"^\s*(?:这(?:并)?不是|(?:并)?不是|并非|(?:这)?不只是|(?:这)?不仅仅?是)"
    r"([^，。！？；,\n]{3,32})[，,]\s*(?:而|更)是([^，。！？；,\n]{3,32})[。！？!?；;]?\s*$"
)
ABSTRACT = re.compile(
    r"功能优化|效率提升|打破边界|价值创造|体验升级|系统性|能力跃迁|高质量发展|"
    r"赋能|全方位|多维度|重塑|价值重构|生态|全链路|底层逻辑"
)
# Observable anchors, not proof. Plain adjectives, a bare digit, or an uncited percentage
# are deliberately not enough to suppress a finding.
DETAIL = re.compile(
    r"(?:\d(?:[\d.,]*\d)?\s*(?:毫秒|秒|分钟|小时|天|字节|GB(?![A-Za-z])|MB(?![A-Za-z])|ms(?![A-Za-z])|Hz(?![A-Za-z])|伏|℃|m[³3]|千克|kg(?![A-Za-z])|元|例|份|条|次|页|题|台|张|个(?:接入点|节点|样本|情境|请求|设备|岗位|版本|页面)))|"
    r"(?:\d+\s*/\s*\d+)|"
    r"(?:(?:对照|实测|复测|抽样|人工复核|评测|测试集)[^。！？\n]{0,28}\d[^。！？\n]{0,12}[%％])|"
    r"(?:(?:见|依据|参照|引自|据)[^。！？\n]{0,18}(?:第\s*[一二三四五六七八九十\d]+\s*[条章页节]|(?:图|表)\s*[A-Za-z\d]+|doi:|\[\d+\]))|"
    r"(?:GB/T\s*\d+|RFC\s*\d+|(?:doi|DOI)\s*:\s*10\.\d+|《[^》]{2,40}》[^。！？\n]{0,12}第\s*[一二三四五六七八九十\d]+\s*[条章页节])|"
    r"(?:(?:写入|存入|导出为|输出|返回|保存到|重试|出现|报错)[^。！？\n]{0,24}"
    r"(?:\.(?:csv|xlsx|jsonl|json|pdf|sqlite|png|txt)(?![A-Za-z0-9_])|(?:HTTP\s*)?[45]\d{2}(?!\d)|工单号|错误码))",
    flags=re.IGNORECASE,
)
QUOTED_EXAMPLE = re.compile(r"「[^」\n]*」|『[^』\n]*』|“[^”\n]*”|(?<!\\)\x60[^\x60\n]*\x60")
QUOTE_OR_INLINE_CODE = re.compile(QUOTED_EXAMPLE.pattern + r"|《[^》\n]*》")
MD_BOUNDARY = re.compile(r"^\s*(?:#{1,6}\s|>|[|]|---+\s*$)")
MD_LIST = re.compile(r"^\s*(?:[-+*]\s+|\d+[.)]\s+)")
SENTENCE = re.compile(r"[^。！？!?；;]+[。！？!?；;]?")
CLAUSE = re.compile(r"[^，,。！？!?；;]+")
MIRROR_ID = "context-mirrored-conclusion"
CHAIN_ID = "context-empty-promise-chain"


def editorial_blocks(path: Path, allow_docx: bool):
    """Group continuous prose; headings, quote blocks, code and ignored lines are boundaries."""
    is_docx = path.suffix.lower() == ".docx"
    block = []
    for lineno, text in iter_units(path, allow_docx):
        if (block and lineno != block[-1][0] + 1) or is_docx:
            if block:
                yield block
            block = []
        if MD_BOUNDARY.match(text):
            if block:
                yield block
            block = []
            continue
        list_item = MD_LIST.match(text)
        if list_item:
            if block:
                yield block
            block = [(lineno, " " * list_item.end() + text[list_item.end():])]
        else:
            block.append((lineno, text))
    if block:
        yield block


def review_file(path: Path, allowed_categories: set[str], allow_docx: bool) -> list[dict]:
    """Review rhetoric with neighboring evidence, without assigning authorship."""
    hits = []
    for block in editorial_blocks(path, allow_docx):
        raw = "\n".join(text for _, text in block)
        # Ignore words inside quoted examples or code but preserve the original coordinates.
        visible = QUOTE_OR_INLINE_CODE.sub(lambda m: " " * len(m[0]), raw)
        detail_visible = QUOTED_EXAMPLE.sub(lambda m: " " * len(m[0]), raw)
        sentences = list(SENTENCE.finditer(visible))
        suppressed = set()
        previous = None

        def report(match, start, rule_id, category, display, why):
            end = match.end()
            while end > start and raw[end-1].isspace():
                end -= 1
            line_offset = raw.count("\n", 0, start)
            column = start - raw.rfind("\n", 0, start)
            hits.append({
                "file": str(path), "line": block[line_offset][0], "column": column,
                "id": rule_id, "category": category, "severity": "high",
                "match": raw[start:end], "display": display, "why": why,
            })

        def has_details(first, last):
            # A nearby detail can be the explanation for an otherwise generic opening.
            # This intentionally favors under-reporting over false alarms.
            return any(DETAIL.search(detail_visible[s.start():s.end()]) for s in sentences[first:last])

        if "zh-contrast" in allowed_categories:
            for i, sentence in enumerate(sentences):
                if not sentence[0].strip():
                    previous = None
                    continue
                current = MIRROR.fullmatch(sentence[0])
                if current and all(ABSTRACT.search(x) for x in current.groups()):
                    if previous is not None and not has_details(max(0, previous-1), i+2):
                        old = sentences[previous]
                        start = old.start() + len(old[0]) - len(old[0].lstrip())
                        report(sentence, start, MIRROR_ID, "对举排比", "连用同一反转句式，结论仍抽象",
                               "两句都用否定前半句、抬高后半句的结构，附近没找到可识别的说明。"
                               "把真正的区别写成做法、例子或结果；有证据的对照可保留。")
                        suppressed.update(range(previous, i+1))
                        previous = None
                    else:
                        previous = i
                else:
                    previous = None

        if "zh-hollow" not in allowed_categories:
            continue
        for i, sentence in enumerate(sentences):
            if i in suppressed or has_details(max(0, i-1), i+2):
                continue
            # Require all three roles in order, in three distinct clauses within one sentence.
            # Repeated keywords in one clause, or a real technical term on its own, cannot count.
            clauses = list(CLAUSE.finditer(sentence[0]))
            pos = 0
            selected = []
            for clause in clauses:
                # Fold line wraps to spaces without changing offsets.
                text = clause[0].replace("\n", " ")
                match = CLAUSE_ROLES[pos].search(text)
                if match:
                    selected.append(clause.start() + match.start())
                    pos += 1
                    if pos == len(CLAUSE_ROLES):
                        break
            if pos == len(CLAUSE_ROLES):
                start = sentence.start() + selected[0]
                while raw[start].isspace():
                    start += 1
                report(sentence, start, CHAIN_ID, "空洞判断", "起势、动作和成效连成一串，但缺少落点",
                       "同一句依次套了立意、行动和成果三个框架，附近没找到可识别的例证。"
                       "保留想说的动作，补处理对象或一个能核对的结果。")
    return hits


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="复核中文文稿的模板化表达，不判断作者身份")
    parser.add_argument("--profile", choices=("editorial", "lexicon"), default="editorial",
                        help="editorial 看上下文和成串句式（默认）；lexicon 逐项扫描词表")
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

    labels = {c["id"]: c["name"] for c in categories}
    wanted = set(args.category or labels)
    unknown = wanted - labels.keys()
    if unknown:
        print(f"未知分类 id：{', '.join(sorted(unknown))}", file=sys.stderr)
        return 1
    if args.profile == "lexicon":
        selected = {labels[category] for category in wanted}
        rules = [r for r in load_rules() if r["category"] in selected]

    threshold = SEVERITY_RANK[args.min_severity]
    allow_docx = not args.no_docx
    all_hits = []
    for path in iter_files(args.targets, allow_docx=allow_docx):
        if args.profile == "lexicon":
            hits = scan_file(path, rules, allow_docx=allow_docx)
        else:
            hits = review_file(path, wanted, allow_docx=allow_docx)
        all_hits.extend(h for h in hits if SEVERITY_RANK[h["severity"]] <= threshold)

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
