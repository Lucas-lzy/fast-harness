"""记忆（文件）业务单元测试。"""

from __future__ import annotations

from backend.app.services.lead_agent_service import LeadAgentService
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
