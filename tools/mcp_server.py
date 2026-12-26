"""Local text-only MCP adapter. No file access exposed to clients."""
from pathlib import Path
import sys
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from documents import Filters, filtered
from scan import load_rules, review_file, scan_file

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer


server = MCPServer("feg")
rules = load_rules()


@server.tool()
def scan_text(text: str, profile: Literal["editorial", "lexicon"] = "editorial",
              exclude_quotes: bool = True, exclude_code: bool = True,
              exclude_references: bool = True) -> dict:
    """Review up to 100,000 Chinese text characters for writing patterns. Returns up to 300 findings with line and column. Does not infer authorship."""
    if len(text) > 100_000:
        raise ValueError("请分段提交，每段不超过 100000 字符")
    options = Filters(exclude_quotes, exclude_code, exclude_references)
    units = filtered(enumerate(text.splitlines(), 1), options)
    path = Path("input.md")
    if profile == "editorial":
        hits = review_file(path, {"zh-contrast", "zh-hollow"}, False, units=units)
    else:
        hits = scan_file(path, rules, False, units=units)
    hits.sort(key=lambda h: (h["line"], h["column"]))
    return {"count": len(hits), "hits": hits[:300], "truncated": len(hits) > 300}


if __name__ == "__main__":
    server.run(transport="stdio")
