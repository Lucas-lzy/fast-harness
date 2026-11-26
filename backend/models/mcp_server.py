"""MCP server 数据模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class MCPServer(BaseModel):
    """MCP server 配置。

    属性:
        id: 唯一标识。
        name: 名称。
        transport: 传输方式（stdio / sse / streamable_http）。
        config: 连接配置（{command, args} 或 {url}）。
        enabled: 是否启用。
    """

    id: str = ""
    name: str = ""
    transport: str = "stdio"
    config: dict = Field(default_factory=dict)
    enabled: bool = True
