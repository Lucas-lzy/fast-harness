"""MCP server REST 路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.app.services.mcp_service import MCPService
from backend.models.mcp_server import MCPServer
from backend.tools.mcp_client import MCPClient

router = APIRouter(prefix="/api/mcp-servers", tags=["mcp-servers"])


@router.get("")
def list_servers() -> list[MCPServer]:
    """列出全部 MCP server。"""
    return MCPService().list()


@router.post("")
def create_server(server: MCPServer) -> MCPServer:
    """创建 MCP server。"""
    return MCPService().create(server)


@router.get("/{server_id}")
def get_server(server_id: str) -> MCPServer:
    """按 id 取 MCP server。"""
    server = MCPService().get(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="MCP server 不存在")
    return server


@router.put("/{server_id}")
def update_server(server_id: str, server: MCPServer) -> MCPServer:
    """更新 MCP server。"""
    updated = MCPService().update(server_id, server)
    if updated is None:
        raise HTTPException(status_code=404, detail="MCP server 不存在")
    return updated


@router.delete("/{server_id}")
def delete_server(server_id: str) -> dict:
    """删除 MCP server。"""
    MCPService().delete(server_id)
    return {"ok": True}


@router.get("/{server_id}/tools")
async def list_tools(server_id: str):
    """连接该 MCP server 并返回其工具列表。"""
    server = MCPService().get_decrypted(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="MCP server 不存在")
    client = MCPClient(server.name, server.transport, server.config)
    try:
        await client.connect()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"连接失败：{exc}")
    try:
        return await client.list_tools()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"获取工具列表失败：{exc}")
    finally:
        await client.close()


@router.post("/{server_id}/call")
async def call_tool(server_id: str, payload: dict):
    """调用该 MCP server 的一个工具。payload: {tool_name, arguments}"""
    server = MCPService().get_decrypted(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="MCP server 不存在")
    client = MCPClient(server.name, server.transport, server.config)
    try:
        await client.connect()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"连接失败：{exc}")
    try:
        result = await client.call_tool(payload.get("tool_name", ""), payload.get("arguments", {}))
        return {"result": result}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"调用失败：{exc}")
    finally:
        await client.close()
