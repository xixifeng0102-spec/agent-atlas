"""Consume the trusted local teaching MCP service over stdio."""

import argparse
import asyncio
from pathlib import Path
import sys

from mcp import Client, StdioServerParameters, stdio_client


async def main(chapter19=False):
    here = Path(__file__).resolve().parent
    server = here / "catalog_fixture.py"
    if chapter19:
        server = here.parents[1] / "mcp-server" / "examples" / "catalog_server.py"
    params = StdioServerParameters(command=sys.executable, args=["-B", str(server)])
    async with Client(stdio_client(params)) as client:
        assert client.protocol_version == "2026-07-28"
        assert client.server_capabilities.tools is not None
        assert client.server_capabilities.resources is not None
        assert client.server_capabilities.prompts is not None
        tools = await client.list_tools()
        assert [tool.name for tool in tools.tools] == ["lookup_title"]
        title = await client.call_tool("lookup_title", {"record_id": "paper-001"})
        assert title.is_error is False
        assert title.structured_content == {
            "record_id": "paper-001",
            "title": "工具选择实验",
        }
        missing = await client.call_tool("lookup_title", {"record_id": "paper-007"})
        assert missing.is_error is True
        resources = await client.list_resources()
        policy_uri = resources.resources[0].uri
        assert str(policy_uri) == "catalog://policy/borrowing"
        policy = await client.read_resource(policy_uri)
        assert "借阅须另向教学柜台申请" in policy.contents[0].text
        prompts = await client.list_prompts()
        assert [prompt.name for prompt in prompts.prompts] == ["review_outline"]
        outline = await client.get_prompt("review_outline", {"record_id": "paper-001"})
        assert "待核实问题" in outline.messages[0].content.text
        print("协议", client.protocol_version)
        print("目录", title.structured_content)
        print("缺失记录", missing.is_error)
        print("资源", policy_uri)
        print("模板", outline.messages[0].content.text)

    async with Client(stdio_client(params), mode="legacy") as client:
        assert client.protocol_version == "2025-11-25"
        result = await client.call_tool("lookup_title", {"record_id": "paper-002"})
        assert result.structured_content == {
            "record_id": "paper-002",
            "title": "上下文管理实验",
        }
        print("兼容协议", client.protocol_version)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--chapter19", action="store_true")
    asyncio.run(main(parser.parse_args().chapter19))
