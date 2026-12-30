"""Exercise the server contract through the SDK's in-process client."""

import asyncio

from mcp import Client

from catalog_server import server


async def main():
    async with Client(server) as client:
        tools = (await client.list_tools()).tools
        assert len(tools) == 1 and tools[0].name == "lookup_title"
        tool = tools[0]
        assert tool.input_schema["required"] == ["record_id"]
        assert "title" in tool.output_schema["properties"]

        result = await client.call_tool("lookup_title", {"record_id": "paper-002"})
        assert result.is_error is False
        assert result.structured_content == {
            "record_id": "paper-002",
            "title": "上下文管理实验",
        }

        for arguments in ({}, {"record_id": "bad-id"}, {"record_id": "paper-007"}):
            failure = await client.call_tool("lookup_title", arguments)
            assert failure.is_error is True
            assert failure.structured_content is None

        resources = (await client.list_resources()).resources
        assert len(resources) == 1
        assert resources[0].mime_type == "text/plain"
        print("声明、成功查找、缺参数、格式错误、无记录、资源元数据通过")


if __name__ == "__main__":
    asyncio.run(main())
