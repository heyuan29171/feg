"""Exercise a real stdio transport if the optional SDK is installed."""
import asyncio
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest


@unittest.skipUnless(find_spec("mcp"), "install mcp")
class MCPTests(unittest.TestCase):
    def test_stdio(self):
        asyncio.run(asyncio.wait_for(self.session(), timeout=30))

    async def session(self):
        from mcp import ClientSession, StdioServerParameters, stdio_client
        script = Path(__file__).resolve().parents[1] / "tools" / "mcp_server.py"
        params = StdioServerParameters(command=sys.executable, args=[str(script)])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                self.assertEqual([tool.name for tool in tools.tools], ["scan_text"])
                answer = await session.call_tool("scan_text", {"text": "值得注意的是", "profile": "lexicon"})
                self.assertIn("conn-notably", answer.content[0].text)
                answer = await session.call_tool("scan_text", {"text": "“值得注意的是”", "profile": "lexicon"})
                self.assertNotIn("conn-notably", answer.content[0].text)
