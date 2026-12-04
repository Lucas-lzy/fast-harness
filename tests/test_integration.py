"""集成测试：真实模型跑「场景 + 命中工具参数封装」。

依赖：已启用模型组。无模型组时自动 skip。
"""

from __future__ import annotations

import asyncio

import pytest

from backend.agent.agent_loop import AgentLoop
from backend.agent.ask_tool import AskTool
from backend.agent.context import ContextAssembler
from backend.agent.model_router import ModelRouter
from backend.agent.tool_executor import ToolExecutor
from backend.app.services.model_group_service import ModelGroupService
from backend.models.lead_agent import LeadAgent
from backend.tools import build_basic_tools


def _require_model():
    if ModelGroupService().get_enabled_decrypted() is None:
        pytest.skip("未启用模型组")


async def _run_lead_task(workspace, venv_manager, task, ask_answer="选项A"):
    """构建基础工具集跑一轮，返回最终文本。"""
    router = ModelRouter(ModelGroupService())
    agent = LeadAgent(name="t", agent_md="你是助手，简洁回答。",
                      workspace=str(workspace), authorized_dirs=[str(workspace)])

    async def confirm(kind, desc, opts, detail=None):
        return "allow_once"

    async def persist(path):
        pass

    async def ask(question, options, recommendation):
        return ask_answer

    registry = build_basic_tools(str(workspace), venv_manager)
    registry.add(AskTool(ask))
    executor = ToolExecutor(registry, str(workspace), [str(workspace)], confirm, persist)
    loop = AgentLoop(router, executor, "pro")

    system = ContextAssembler.build_lead_system(agent)
    conv = [{"role": "user", "content": task}]
    parts = []

    async def on_token(t):
        parts.append(t)

    await loop.run(system, conv, on_token)
    return "".join(parts)


def test_python_tool_e2e(tmp_path, venv_manager):
    """真实模型命中 python 工具：参数封装正确 + 场景完成。"""
    _require_model()
    result = asyncio.run(_run_lead_task(tmp_path, venv_manager, "用 python 计算 12*34，只输出结果数字"))
    assert "408" in result, result


def test_file_tool_e2e(tmp_path, venv_manager):
    """真实模型命中 file 工具：参数封装正确 + 场景完成。"""
    _require_model()
    asyncio.run(_run_lead_task(tmp_path, venv_manager, f"在 {tmp_path} 下创建 result.txt，内容写 hello-world"))
    assert (tmp_path / "result.txt").exists(), "文件未创建"
    assert "hello-world" in (tmp_path / "result.txt").read_text(encoding="utf-8")
