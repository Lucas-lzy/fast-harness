"""MCP 集成测试：连接测试 MCP server，通用 agent 调用 MCP 工具。"""

from __future__ import annotations

import asyncio

import pytest

from backend.agent.agent_loop import AgentLoop
from backend.agent.ask_tool import AskTool
from backend.agent.context import ContextAssembler
from backend.agent.delegator import DelegateTool
from backend.agent.model_router import ModelRouter
from backend.agent.sub_agent import SubAgentFactory
from backend.agent.tool_executor import ToolExecutor
from backend.app.services.model_group_service import ModelGroupService
from backend.models.lead_agent import LeadAgent
from backend.tools import build_basic_tools
from backend.tools.mcp_manager import MCPManager
from backend.tools.search_tool import SearchTool

# 测试用 stdio MCP server
SERVER = [{
    "name": "test",
    "transport": "stdio",
    "config": {"command": ".venv/Scripts/python.exe", "args": ["tmp/mcp_test_server.py"]},
}]


def _require_model():
    if ModelGroupService().get_enabled_decrypted() is None:
        pytest.skip("未启用模型组")


def test_mcp_general_agent(tmp_path, venv_manager):
    """通用 agent 委派调用 MCP 工具（add 3+4=7）。"""
    _require_model()

    async def run():
        mgr = MCPManager(SERVER)
        await mgr.connect()
        try:
            assert len(mgr.tools) == 2, [t.name for t in mgr.tools]

            router = ModelRouter(ModelGroupService())
            sem = asyncio.Semaphore(10)

            async def confirm(kind, desc, opts, detail=None):
                return "allow_once"

            async def persist(p):
                pass

            async def ask(q, o, r):
                return "a"

            factory = SubAgentFactory(router, venv_manager, confirm, persist, mcp_tools=mgr.tools)
            agent = LeadAgent(name="t", agent_md="你是助手", workspace=str(tmp_path), authorized_dirs=[str(tmp_path)])
            registry = build_basic_tools(str(tmp_path), venv_manager)
            registry.add(SearchTool())
            registry.add(DelegateTool(factory, str(tmp_path), [str(tmp_path)], sem))
            registry.add(AskTool(ask))
            executor = ToolExecutor(registry, str(tmp_path), [str(tmp_path)], confirm, persist)
            loop = AgentLoop(router, executor, "pro")
            system = ContextAssembler.build_lead_system(agent)

            conv = [{"role": "user", "content": "委派通用 agent 用 MCP 的 add 工具计算 3+4，然后告诉我结果"}]
            parts = []

            async def on_token(t):
                parts.append(t)

            await loop.run(system, conv, on_token)
            result = "".join(parts)
            assert "7" in result, result
        finally:
            await mgr.close()

    asyncio.run(run())
