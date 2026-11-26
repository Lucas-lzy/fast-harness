"""MCP 管理器：连接多个 MCP server，聚合其工具。"""

from __future__ import annotations

from backend.tools.base import Tool
from backend.tools.mcp_client import MCPClient


class MCPTool(Tool):
    """包装单个 MCP 工具为内置 Tool（调用时走 MCP client）。"""

    def __init__(self, name: str, description: str, parameters: dict, client: MCPClient) -> None:
        """初始化 MCP 工具。

        参数:
            name: 工具名。
            description: 描述。
            parameters: 参数 JSON Schema。
            client: 所属 MCP client。
        """
        self.name = name
        self.description = description
        self.parameters = parameters
        self.is_high_risk = True  # MCP 工具调用需确认
        self._client = client

    async def execute(self, **kwargs) -> str:
        """调用 MCP 工具，返回文本结果。"""
        return await self._client.call_tool(self.name, kwargs)


class MCPManager:
    """连接所有启用的 MCP server 并聚合其工具（启动即连 + 保活）。"""

    def __init__(self, servers: list[dict]) -> None:
        """初始化管理器。

        参数:
            servers: MCP server 配置列表 [{name, transport, config}]。
        """
        self._servers = servers
        self._clients: list[MCPClient] = []
        self._tools: list[MCPTool] = []

    async def connect(self) -> None:
        """连接所有 server，并聚合工具。"""
        for s in self._servers:
            client = MCPClient(s["name"], s.get("transport", "stdio"), s.get("config", {}))
            await client.connect()
            self._clients.append(client)
            for t in await client.list_tools():
                self._tools.append(MCPTool(t["name"], t["description"], t["parameters"], client))

    @property
    def tools(self) -> list[MCPTool]:
        """返回聚合的 MCP 工具列表。"""
        return self._tools

    async def close(self) -> None:
        """关闭所有连接。"""
        for c in self._clients:
            await c.close()
        self._clients = []
        self._tools = []
