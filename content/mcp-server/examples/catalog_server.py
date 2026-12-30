"""Read-only catalog of fictional records for a trusted local MCP subprocess."""

from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

server = MCPServer("Teaching Catalog")
RECORDS = {"paper-001": "工具选择实验", "paper-002": "上下文管理实验"}


class Entry(BaseModel):
    record_id: str
    title: str


@server.tool()
def lookup_title(
    record_id: Annotated[str, Field(pattern=r"^paper-[0-9]{3}$")],
) -> Entry:
    """Look up the title of a teaching record by its record ID."""
    if record_id not in RECORDS:
        raise ToolError("NOT_FOUND: 该教学编号没有记录")
    return Entry(record_id=record_id, title=RECORDS[record_id])


@server.resource("catalog://policy/borrowing", mime_type="text/plain")
def borrowing_policy() -> str:
    return "教学档案只提供目录查询。借阅须另向教学柜台申请。"


@server.prompt()
def review_outline(record_id: str) -> str:
    return f"为教学记录 {record_id} 拟一份复核提纲，列出已核实资料和待核实问题。"


if __name__ == "__main__":
    server.run(transport="stdio")
