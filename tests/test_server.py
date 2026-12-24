"""Smoke test: the MCP server starts and its tools work. Skipped if mcp isn't installed."""

import asyncio
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


async def _call(tool, args):
    params = StdioServerParameters(command=sys.executable, args=["server.py"], cwd=str(ROOT))
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            names = [t.name for t in (await s.list_tools()).tools]
            res = await s.call_tool(tool, args)
            return names, res.content[0].text


def test_server_lists_tools_and_scores_a_file():
    names, text = asyncio.run(_call("score_file", {"path": "examples/ebi_farmed_salmon.json"}))
    assert {"score_file", "score_accession", "score_batch", "list_rubric", "explain_item"} <= set(names)
    assert "AQUAFAIR" in text
