"""集成测试：使用真实模型跑通工具调用 / 委派 / 反问。

依赖：已启用模型组。无模型组时自动 skip。
"""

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
from backend.tools.search_tool import SearchTool


def _require_model():
    if ModelGroupService().get_enabled_decrypted() is None:
        pytest.skip("未启用模型组")


async def _run_lead_task(workspace, venv_manager, task, ask_answer="选项A"):
    """构建完整 lead 工具集（基础 + 委派 + 反问）并跑一轮，返回最终文本。"""
    router = ModelRouter(ModelGroupService())
    semaphore = asyncio.Semaphore(10)
    agent = LeadAgent(name="t", agent_md="你是助手，简洁回答。",
                      workspace=str(workspace), authorized_dirs=[str(workspace)])

    async def confirm(kind, desc, opts, detail=None):
        return "allow_once"

    async def persist(path):
        pass

    async def ask(question, options, recommendation):
        return ask_answer

    factory = SubAgentFactory(
        router, venv_manager, confirm, persist,
        browser_storage_path=str(workspace / "browser_state.json"),
        browser_headless=True,
    )
    registry = build_basic_tools(str(workspace), venv_manager)
    registry.add(SearchTool())
    registry.add(DelegateTool(factory, str(workspace), [str(workspace)], semaphore))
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
    _require_model()
    result = asyncio.run(_run_lead_task(tmp_path, venv_manager, "用 python 计算 12*34，只输出结果数字"))
    assert "408" in result, result


def test_file_tool_e2e(tmp_path, venv_manager):
    _require_model()
    asyncio.run(_run_lead_task(tmp_path, venv_manager, f"在 {tmp_path} 下创建 result.txt，内容写 hello-world"))
    assert (tmp_path / "result.txt").exists(), "文件未创建"
    assert "hello-world" in (tmp_path / "result.txt").read_text(encoding="utf-8")


def test_delegate_e2e(tmp_path, venv_manager):
    _require_model()
    result = asyncio.run(_run_lead_task(
        tmp_path, venv_manager,
        "委派 code agent 用 python 计算 7*8 并返回结果，然后你把结果告诉我",
    ))
    assert "56" in result, result


def test_search_e2e(tmp_path, venv_manager):
    _require_model()
    result = asyncio.run(_run_lead_task(
        tmp_path, venv_manager,
        "用 search 工具搜索 Python 编程语言，然后把前几个结果的标题告诉我",
    ))
    assert "python" in result.lower(), result


def test_browser_e2e(tmp_path, venv_manager):
    _require_model()
    result = asyncio.run(_run_lead_task(
        tmp_path, venv_manager,
        "委派浏览器 agent 打开 https://example.com 并告诉我页面标题",
    ))
    assert "example" in result.lower(), result
