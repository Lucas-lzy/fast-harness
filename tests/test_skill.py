"""Skill 单元测试 + 集成测试。"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from backend.agent.agent_loop import AgentLoop
from backend.agent.ask_tool import AskTool
from backend.agent.context import ContextAssembler
from backend.agent.delegator import DelegateTool
from backend.agent.model_router import ModelRouter
from backend.agent.sub_agent import SubAgentFactory
from backend.agent.tool_executor import ToolExecutor
from backend.app.services.model_group_service import ModelGroupService
from backend.app.services.skill_service import SkillService
from backend.models.lead_agent import LeadAgent
from backend.models.skill import Skill
from backend.tools import build_basic_tools


def test_skill_service(storage, tmp_path):
    """Skill CRUD + 授权查询。"""
    svc = SkillService(storage=storage, data_dir=tmp_path)
    s = svc.create(Skill(name="greeting", description="问候", instructions="你是问候 skill"))
    assert svc.get(s.id).name == "greeting"
    assert svc.get_by_name("greeting").id == s.id

    # 默认授权全部
    assert [x.name for x in svc.list_for_lead("lead-1")] == ["greeting"]

    # 限制授权
    svc.create(Skill(name="secret", description="x", instructions="y", authorized_lead_agent_ids=["lead-2"]))
    names = [x.name for x in svc.list_for_lead("lead-1")]
    assert "greeting" in names and "secret" not in names

    svc.delete(s.id)
    assert svc.get(s.id) is None


def test_skill_import(storage, tmp_path):
    """目录导入：skill.json + instructions.md + scripts/。"""
    import json

    svc = SkillService(storage=storage, data_dir=tmp_path)
    pkg = tmp_path / "mypkg"
    (pkg / "scripts").mkdir(parents=True)
    (pkg / "skill.json").write_text(
        json.dumps({"name": "imp", "description": "导入的", "author": "me", "version": "1.0"}),
        encoding="utf-8",
    )
    (pkg / "instructions.md").write_text("你是导入的 skill", encoding="utf-8")
    (pkg / "scripts" / "run.py").write_text("print('hi')", encoding="utf-8")

    s = svc.import_skill(str(pkg))
    assert s.name == "imp"
    assert s.instructions == "你是导入的 skill"
    assert (Path(svc.get(s.id).scripts_dir) / "scripts" / "run.py").exists()


def _require_model():
    if ModelGroupService().get_enabled_decrypted() is None:
        pytest.skip("未启用模型组")


def test_skill_agent_e2e(tmp_path, venv_manager):
    """lead 命中 skill 并委派 skill agent 执行。"""
    _require_model()

    async def run():
        skill_service = SkillService(data_dir=tmp_path)
        skill_service.create(Skill(
            name="calc",
            description="计算 skill，负责算术计算",
            instructions="你是计算 skill。用 python 工具完成计算，只输出结果数字。",
        ))
        router = ModelRouter(ModelGroupService())
        sem = asyncio.Semaphore(10)

        async def confirm(kind, desc, opts, detail=None):
            return "allow_once"

        async def persist(p):
            pass

        async def ask(q, o, r):
            return "a"

        factory = SubAgentFactory(router, venv_manager, confirm, persist, skill_service=skill_service)
        agent = LeadAgent(name="t", agent_md="你是助手", workspace=str(tmp_path), authorized_dirs=[str(tmp_path)])
        registry = build_basic_tools(str(tmp_path), venv_manager)
        registry.add(DelegateTool(factory, str(tmp_path), [str(tmp_path)], sem))
        registry.add(AskTool(ask))
        executor = ToolExecutor(registry, str(tmp_path), [str(tmp_path)], confirm, persist)
        loop = AgentLoop(router, executor, "pro")
        skills = skill_service.list_for_lead(agent.id)
        system = ContextAssembler.build_lead_system(
            agent, [{"name": s.name, "description": s.description} for s in skills],
        )

        conv = [{"role": "user", "content": "用 calc skill 计算 5*6 并告诉我结果"}]
        parts = []

        async def on_token(t):
            parts.append(t)

        await loop.run(system, conv, on_token)
        result = "".join(parts)
        assert "30" in result, result

    asyncio.run(run())
