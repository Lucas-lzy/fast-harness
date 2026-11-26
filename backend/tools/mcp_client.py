"""MCP 客户端：连接 MCP server，发现工具、调用工具（OpenAI function calling 格式）。"""

from __future__ import annotations

from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MCPClient:
    """单个 MCP server 的客户端。

    属性:
        name: server 名称。
        transport: 传输方式（stdio / sse / streamable_http）。
        config: 连接配置（{command, args} 或 {url, api_key}）。
    """

    def __init__(self, name: str, transport: str = "stdio", config: dict | None = None) -> None:
        """初始化客户端。

        参数:
            name: server 名称。
            transport: 传输方式。
            config: 连接配置。
        """
        self.name = name
        self.transport = transport
        self.config = config or {}
        self._session: ClientSession | None = None
        self._exit_stack: AsyncExitStack | None = None

    async def connect(self) -> None:
        """建立连接并初始化会话（stdio / sse / streamable_http）。"""
        self._exit_stack = AsyncExitStack()
        transport = self.transport

        if transport == "stdio":
            params = StdioServerParameters(
                command=self.config.get("command", ""),
                args=self.config.get("args", []),
            )
            read, write = await self._exit_stack.enter_async_context(stdio_client(params))
        elif transport == "sse":
            from mcp.client.sse import sse_client

            read, write = await self._exit_stack.enter_async_context(
                sse_client(self.config.get("url", ""), headers=self._auth_headers())
            )
        elif transport == "streamable_http":
            import httpx2
            from mcp.client.streamable_http import streamable_http_client

            http_client = httpx2.AsyncClient(headers=self._auth_headers())
            await self._exit_stack.enter_async_context(http_client)
            read, write = await self._exit_stack.enter_async_context(
                streamable_http_client(self.config.get("url", ""), http_client=http_client)
            )
        else:
            raise NotImplementedError(f"transport {transport} 暂未实现")

        self._session = await self._exit_stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()

    def _auth_headers(self) -> dict:
        """api_key 转成 Authorization Bearer 头。"""
        api_key = self.config.get("api_key", "")
        return {"Authorization": f"Bearer {api_key}"} if api_key else {}

    async def list_tools(self) -> list[dict]:
        """返回工具列表（OpenAI function calling 格式）。"""
        assert self._session is not None, "未连接"
        result = await self._session.list_tools()
        return [
            {
                "name": t.name,
                "description": t.description or "",
                "parameters": t.input_schema or {"type": "object", "properties": {}},
            }
            for t in result.tools
        ]

    async def call_tool(self, name: str, arguments: dict) -> str:
        """调用工具，返回文本结果。"""
        assert self._session is not None, "未连接"
        result = await self._session.call_tool(name, arguments)
        return "\n".join(getattr(c, "text", str(c)) for c in result.content)

    async def close(self) -> None:
        """关闭会话与传输。"""
        if self._exit_stack is not None:
            await self._exit_stack.aclose()
            self._exit_stack = None
            self._session = None
