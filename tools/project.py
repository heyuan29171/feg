"""Optional project-specific literal matches. Never execute user patterns."""
import json
import re


def project_config(path):
    if path is None:
        return (), set(), []
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or set(data) - {"allow", "ignore_ids", "terms"}:
        raise ValueError("配置须为 JSON 对象，可用字段为 allow、ignore_ids 和 terms")
    for key in ("allow", "ignore_ids"):
        values = data.get(key, [])
        if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError(f"{key} 应为非空字符串组成的数组")
    terms = data.get("terms", [])
    if not isinstance(terms, list):
        raise ValueError("terms 应为词条数组")
    custom = []
    for n, item in enumerate(terms, 1):
        if not isinstance(item, dict) or set(item) - {"text", "severity", "why"}:
            raise ValueError(f"terms 第 {n} 条字段不正确")
        text, severity = item.get("text"), item.get("severity", "medium")
        why = item.get("why", "请按项目约定复核。")
        if (not isinstance(text, str) or not text.strip() or not isinstance(why, str)
                or severity not in ("high", "medium", "low")):
            raise ValueError(f"terms 第 {n} 条文字或级别无效")
        custom.append(dict(id=f"custom-{n}", category="项目词表", display=text,
                           severity=severity, regex=re.compile(re.escape(text)), why=why))
    return tuple(sorted(data.get("allow", []), key=len, reverse=True)), set(data.get("ignore_ids", [])), custom
