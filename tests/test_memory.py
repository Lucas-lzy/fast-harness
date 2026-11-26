"""记忆（文件）单元 + 集成测试。"""

from __future__ import annotations

import asyncio

import pytest

from backend.agent.memory_analyzer import MemoryAnalyzer
from backend.agent.model_router import ModelRouter
from backend.app.services.lead_agent_service import LeadAgentService
from backend.app.services.model_group_service import ModelGroupService
from backend.models.lead_agent import LeadAgent


def test_agent_files_and_append_memory(storage, tmp_path):
    """配置文件读写 + 追加长期记忆。"""
    las = LeadAgentService(storage=storage, data_dir=tmp_path)
    a = las.create(LeadAgent(name="t", agent_md="你是助手", soul_md="角色：客服"))
    got = las.get(a.id)
    assert got.agent_md == "你是助手"
    assert got.soul_md == "角色：客服"

    las.append_memory(a.id, "- 用户喜欢 Python")
    assert "用户喜欢 Python" in las.get(a.id).memory_md

    got.agent_md = "新的系统提示词"
    las.update(a.id, got)
    assert las.get(a.id).agent_md == "新的系统提示词"


def _require_model():
    if ModelGroupService().get_enabled_decrypted() is None:
        pytest.skip("未启用模型组")


def test_memory_analyzer_e2e(tmp_path):
    """后台记忆分析：从对话提取信息追加到 MEMORY.md。"""
    _require_model()

    async def run():
        las = LeadAgentService(data_dir=tmp_path)
        a = las.create(LeadAgent(name="t", agent_md="你是助手"))
        analyzer = MemoryAnalyzer(ModelRouter(ModelGroupService()), las)
        await analyzer.analyze_and_update(a.id, "我是一名 Python 工程师", "好的")
        got = las.get(a.id)
        assert got.memory_md.strip() != "", "应提取到记忆"

    asyncio.run(run())
